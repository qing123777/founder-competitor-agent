"""Live steps while the main agent searches and checks (ticket #41), through the Run seam.

Before any claim exists, the founder sees what the main agent does for each competitor: opening its pricing
page, reading it, and each tool call it makes meanwhile. Every step, and every claim event, says which
competitor it belongs to, so the page can show one step card per competitor."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from pricing_agent import progress
from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import (
    FAQ_URL,
    PRICING_HTML,
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    Pages,
    confirm,
    kb_company,
    main_and_evaluator,
    propose,
    read_progress,
    tool_steps,
    tool_turns,
    write_seed,
)
from tests.conftest import start_run as _run

PRICE = {"company": "Fernly", "plan": "Pro", "kind": "price", "value_text": "$49 per seat / month"}


def _tool_steps(events: list[dict]) -> list[tuple[str, str]]:
    return [(e["step"], e["caption"]) for e in events if e["claim_id"] is None]


def test_the_main_agent_opens_and_reads_the_page_and_each_tool_call_is_a_step(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(FAQ_URL, f"<html><body><p>{PRICING_QUOTE}</p></body></html>")
    fake_llm.script = main_and_evaluator(
        tool_steps(("read_page", {"url": FAQ_URL}), ("record_claim", {**PRICE, "quote": PRICING_QUOTE}))
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    assert _tool_steps(events) == [
        ("tool_start", "Opening fernly.example/pricing"),
        ("tool_done", "Opening fernly.example/pricing"),
        ("tool_start", "Reading fernly.example/pricing"),
        ("tool_start", "Opening fernly.example/faq"),
        ("tool_done", "Opening fernly.example/faq"),
        ("tool_start", "Recording a fact"),
        ("tool_done", "Recording a fact"),
        ("tool_done", "Reading fernly.example/pricing"),
    ]
    # The page opens before the main agent reads it, and its claims come while it reads.
    steps = [e["step"] for e in events]
    assert steps.index("found") > steps.index("tool_start")
    for e in events:  # never a raw tool name or JSON
        assert "_" not in e["caption"] and "{" not in e["caption"], e["caption"]
    # A run started on a bare pricing page has no confirmed name: its steps go under the page's host.
    assert {e["competitor"] for e in events if e["claim_id"] is None} == {"fernly.example"}
    assert {e["agent"] for e in events if e["claim_id"] is None} == {"main"}


def test_a_page_that_cannot_be_read_ends_its_opening_step_as_failed(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    fake_llm.script = main_and_evaluator(lambda body: {"content": "Nothing to read."})
    with TestClient(create_app(settings)) as client:
        run = _run(client)  # no saved copy of the page: it cannot be fetched
        events, _ = read_progress(client, run["id"])

    assert _tool_steps(events) == [
        ("tool_start", "Opening fernly.example/pricing"),
        ("tool_failed", "Opening fernly.example/pricing"),
    ]


def test_each_competitors_steps_and_claims_say_which_competitor_they_belong_to(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(("record_claim", {**PRICE, "quote": PRICING_QUOTE})),
        proposal=tool_turns(
            [("search_knowledge_base", {"query": "support"})],
            [("propose_competitors", {"product_tags": ["does:customer support"], "competitors": []})],
        ),
    )
    seed = write_seed(tmp_path, [kb_company("fernly", "Fernly", ["does:customer support"])])
    with TestClient(create_app(replace(settings, knowledge_seed=seed))) as client:
        proposed = propose(client)
        competitors = [
            {"name": "Fernly", "pricing_url": PRICING_URL},
            {"name": "Helpwave", "pricing_url": "https://helpwave.example/pricing"},
        ]
        run = confirm(client, proposed["id"], competitors)
        events, _ = read_progress(client, run["id"])

    proposal = [e for e in events if e["claim_id"] is None and e["competitor"] is None]
    search = [e for e in events if e["claim_id"] is None and e["competitor"] is not None]
    assert len(proposal) == 4  # the proposal's own steps (#32) belong to no competitor
    assert [(e["competitor"], e["step"], e["caption"]) for e in search if e["competitor"] == "Helpwave"] == [
        ("Helpwave", "tool_start", "Opening helpwave.example/pricing"),
        ("Helpwave", "tool_failed", "Opening helpwave.example/pricing"),
    ]
    assert search[0]["competitor"] == "Fernly"
    # Tool calls are numbered across the whole run, so a search step never shares the proposal's numbers.
    numbers = [e["tool_call"] for e in events if e["step"] == "tool_start"]
    assert len(numbers) == len(set(numbers))
    # Each claim's events carry its competitor too, from the first one on.
    claims = [e for e in events if e["claim_id"] is not None]
    by_id = {c["id"]: c["company"] for c in run["claims"]}
    assert claims and all(e["competitor"] == by_id[e["claim_id"]] for e in claims)


def test_the_main_agents_other_tools_have_plain_captions() -> None:
    assert progress.tool_caption("record_claim", {"value_text": "x"}) == "Recording a fact"
    assert progress.tool_caption("ask_founder", {"question": "x"}) == "Asking you a question"
    assert progress.reading_caption("https://www.x.com/p?k=v") == "Reading x.com/p"
    assert progress.opening_caption("https://www.x.com/p?k=v") == "Opening x.com/p"
