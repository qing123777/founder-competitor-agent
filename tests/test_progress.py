"""Live progress (ticket #13): what each agent does with each claim, kept in Postgres, streamed over SSE."""

from __future__ import annotations

import json
import uuid
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from pricing_agent import progress
from pricing_agent.app import create_app
from pricing_agent.db import Database
from pricing_agent.limits import RunLimits
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    Pages,
    confirm,
    kb_company,
    main_and_evaluator,
    pricing_page_and_model,
    propose,
    read_progress,
    tool_turns,
    write_seed,
)
from tests.conftest import start_run as _run


def _steps(events: list[dict]) -> list[tuple[str, str]]:
    """Each claim event's step and caption; the main agent's steps with no claim (#41) are left out."""
    return [(e["step"], e["caption"]) for e in _claim_events(events)]


def _claim_events(events: list[dict]) -> list[dict]:
    return [e for e in events if e["claim_id"] is not None]


def test_each_claim_goes_from_found_to_handed_to_checking_to_labelled_with_a_plain_caption(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        everything, end = read_progress(client, run["id"])

    events = _claim_events(everything)
    [claim] = run["claims"]
    assert {e["claim_id"] for e in events} == {claim["id"]}
    assert _steps(events) == [
        ("found", "Found a price: $49 per seat / month"),
        ("handed", "Handed to the evaluator agent"),
        ("checking", "Checking the quote on the saved page…"),
        ("labelled", "Verified"),
    ]
    assert events[-1]["label"] == "verified"
    assert [e["agent"] for e in events] == ["main", "evaluator", "evaluator", None]  # None: done
    assert end == {"status": "done"}


def test_the_stream_replays_stored_progress_and_resumes_after_the_last_event_id(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A reload opens a new stream: it reads the progress so far from Postgres. A reconnecting EventSource
    sends Last-Event-ID and gets only what came after."""
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        first, _ = read_progress(client, run["id"])
        again, _ = read_progress(client, run["id"])
        rest, end = read_progress(client, run["id"], last_event_id=first[1]["id"])

    assert again == first
    assert rest == first[2:]
    assert end == {"status": "done"}


def test_the_stream_is_not_buffered_and_keeps_the_connection_alive(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        with client.stream("GET", f"/api/runs/{run['id']}/progress") as res:
            assert res.headers["content-type"].startswith("text/event-stream")
            assert res.headers["cache-control"] == "no-store"
            assert res.headers["x-accel-buffering"] == "no"
            res.read()
    assert progress.KEEPALIVE_SECONDS <= 15


def test_a_claim_never_handed_over_is_labelled_unknown_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """With one tool call, the spawn of the evaluator agent is refused: the claim never reaches it."""
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(replace(settings, run_limits=RunLimits(max_tool_calls=1)))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    assert _steps(events) == [
        ("found", "Found a price: $49 per seat / month"),
        ("labelled", "Unknown: Tool call limit reached"),
    ]


def test_a_price_code_adds_for_a_contact_sales_page_shows_as_labelled(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(
        PRICING_URL, "<html><body><h1>Enterprise</h1><p>Contact sales to get a quote.</p></body></html>"
    )
    fake_llm.script = main_and_evaluator(lambda body: {"content": "No prices on this page."})
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        everything, _ = read_progress(client, run["id"])

    events = _claim_events(everything)
    [claim] = run["claims"]
    assert [(e["claim_id"], e["step"], e["label"]) for e in events] == [(claim["id"], "labelled", "unknown")]
    assert events[0]["caption"] == f"Unknown: {claim['reason']}"


def test_another_visitor_cannot_read_a_runs_progress(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        client.cookies.clear()
        assert client.get(f"/api/runs/{run['id']}/progress").status_code == 404
        assert client.get("/api/runs/not-a-run/progress").status_code == 404


def test_a_claim_sent_back_to_the_main_agent_shows_why(database_url: str) -> None:
    """Scripted, since the send-back rules come with ticket #6: the event goes back to the main agent."""
    db = Database(database_url)
    db.init_schema()
    run_id = str(uuid.uuid4())
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO runs (id, session_id, product_description, status) VALUES (%s, 's', 'p', 'running')",
            (run_id,),
        )
        source = conn.execute(
            "INSERT INTO sources (run_id, url, source_type, access_state) "
            "VALUES (%s, %s, 'official', 'readable') RETURNING id",
            (run_id, PRICING_URL),
        ).fetchone()
        assert source is not None
        claim = conn.execute(
            "INSERT INTO claims (run_id, company, kind, value_text, source_id) "
            "VALUES (%s, 'Fernly', 'price', '$49', %s) RETURNING id",
            (run_id, source["id"]),
        ).fetchone()
        assert claim is not None
        progress.sent_back(conn, run_id, claim["id"], "quote not on the page")

    [event] = progress.events_after(db, run_id, 0)
    assert (event["step"], event["caption"], event["agent"]) == (
        "sentback",
        "Sent back: quote not on the page",
        "main",
    )
    assert event["claim_id"] == f"c{claim['id']}"
    json.dumps(event)  # goes over the wire as JSON


def _proposed_run(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, pages: Pages, limits: RunLimits | None = None
) -> tuple[dict, list[dict]]:
    """A run started from a description (ticket #11): the main agent proposes Fernly, the founder confirms
    Fernly and Helpwave (whose page has no saved copy), and the price search reads both."""
    pricing_page_and_model(pages, fake_llm)
    fake_llm.script = main_and_evaluator(
        fake_llm.script,
        proposal=tool_turns(
            [("search_knowledge_base", {"query": "support"})],
            [
                (
                    "propose_competitors",
                    {"product_tags": ["does:customer support"], "competitors": [{"kb_id": "fernly"}]},
                )
            ],
        ),
    )
    seed = write_seed(tmp_path, [kb_company("fernly", "Fernly", ["does:customer support"])])
    configured = replace(settings, knowledge_seed=seed)
    if limits:
        # Keep the exact global-limit event order deterministic; parallel scheduling has its own focused test.
        configured = replace(configured, run_limits=limits, max_competitor_workers=1)
    with TestClient(create_app(configured)) as client:
        proposed = propose(client)
        steps, end = read_progress(client, proposed["id"])  # the proposal's own steps (#32), no claims yet
        assert end == {"status": "awaiting_confirmation"}
        assert {(e["step"], e["claim_id"]) for e in steps} == {("tool_start", None), ("tool_done", None)}
        competitors = [
            {"name": "Fernly", "pricing_url": PRICING_URL},
            {"name": "Helpwave", "pricing_url": "https://helpwave.example/pricing"},
        ]
        run = confirm(client, proposed["id"], competitors)
        events, end = read_progress(client, run["id"])
    assert end == {"status": "done"}
    return run, events


def test_a_confirmed_run_shows_the_progress_of_every_competitors_claims(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, pages: Pages
) -> None:
    run, events = _proposed_run(settings, tmp_path, fake_llm, pages)

    by_company = {c["company"]: c["id"] for c in run["claims"]}
    fernly = [(e["step"], e["caption"]) for e in events if e["claim_id"] == by_company["Fernly"]]
    assert fernly == [
        ("found", "Found a price: $49 per seat / month"),
        ("handed", "Handed to the evaluator agent"),
        ("checking", "Checking the quote on the saved page…"),
        ("labelled", "Verified"),
    ]
    [helpwave] = [e for e in events if e["claim_id"] == by_company["Helpwave"]]
    assert (helpwave["step"], helpwave["label"]) == ("labelled", "unknown")
    assert helpwave["caption"].startswith("Unknown: Page could not be read")


def test_a_competitor_reached_after_a_limit_shows_its_unknown_price_as_labelled(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, pages: Pages
) -> None:
    # Proposing uses 2 tool calls, recording Fernly's price the 3rd; handing it on is refused.
    run, events = _proposed_run(settings, tmp_path, fake_llm, pages, RunLimits(max_tool_calls=3))

    by_company = {c["company"]: c["id"] for c in run["claims"]}
    assert [(e["claim_id"], e["step"], e["caption"]) for e in events if e["claim_id"]] == [
        (by_company["Fernly"], "found", "Found a price: $49 per seat / month"),
        (by_company["Fernly"], "labelled", "Unknown: Tool call limit reached"),
        (by_company["Helpwave"], "labelled", "Unknown: Tool call limit reached"),
    ]
