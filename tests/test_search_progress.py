"""Live steps while the main agent searches and checks (ticket #41), through the Run seam.

Before any claim exists, the founder sees what the main agent does for each competitor: opening its pricing
page, reading it, and each tool call it makes meanwhile. Every step, and every claim event, says which
competitor it belongs to, so the page can show one step card per competitor."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

from fastapi.testclient import TestClient

from pricing_agent import progress
from pricing_agent.app import create_app
from pricing_agent.db import Database
from pricing_agent.limits import RunLimits
from pricing_agent.settings import Settings
from tests.conftest import (
    FAQ_URL,
    PRICING_HTML,
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    FakeWeb,
    Pages,
    confirm,
    main_and_evaluator,
    propose,
    read_progress,
    tool_steps,
    tool_turns,
    with_fake_tavily,
)
from tests.conftest import start_run as _run

PRICE = {"company": "Fernly", "plan": "Pro", "kind": "price", "value_text": "$49 per seat / month"}


def _tool_steps(events: list[dict]) -> list[tuple[str, str]]:
    return [(e["step"], e["caption"]) for e in events if e["claim_id"] is None]


def test_an_unreadable_competitor_gets_a_brief_apology_and_reason() -> None:
    assert progress.unavailable_caption("The site's robots.txt asks agents not to read this page") == (
        "Sorry, we couldn't check this product: The site's robots.txt asks agents not to read this page."
    )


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
        ("competitor_done", "Done"),  # its search has ended: its step card says Done only now
    ]
    # The page opens before the main agent reads it, and its claims come while it reads.
    steps = [e["step"] for e in events]
    assert steps.index("found") > steps.index("tool_start")
    for e in events:  # never a raw tool name or JSON
        assert "_" not in e["caption"] and "{" not in e["caption"], e["caption"]
    # A run started on a bare pricing page has no confirmed name: its steps go under the page's host, and
    # so do its claims' events, whatever company name the model wrote (one step card, one column).
    assert {e["competitor"] for e in events} == {"fernly.example"}
    assert {c["company"] for c in run["claims"]} == {"Fernly"}
    assert run["finished_at"] is not None and run["finished_at"] >= events[-1]["at"]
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
        (
            "competitor_done",
            "Sorry, we couldn't check this product: Page could not be read: no saved copy of it.",
        ),
    ]


def test_each_competitors_steps_and_claims_say_which_competitor_they_belong_to(
    settings: Settings, fake_web: FakeWeb, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(("record_claim", {**PRICE, "quote": PRICING_QUOTE})),
        proposal=tool_turns(
            [("search_web", {"query": "support"})],
            [("propose_competitors", {"product_tags": ["does:customer support"], "competitors": []})],
        ),
    )
    with TestClient(create_app(with_fake_tavily(settings, fake_web, []))) as client:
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
        (
            "Helpwave",
            "competitor_done",
            "Sorry, we couldn't check this product: Page could not be read: no saved copy of it.",
        ),
    ]
    assert {e["competitor"] for e in search} == {"Fernly", "Helpwave"}
    # Tool calls are numbered across the whole run, so a search step never shares the proposal's numbers.
    numbers = [e["tool_call"] for e in events if e["step"] == "tool_start"]
    assert len(numbers) == len(set(numbers))
    # Each claim's events carry its competitor too, from the first one on.
    claims = [e for e in events if e["claim_id"] is not None]
    by_id = {c["id"]: c["company"] for c in run["claims"]}
    assert claims and all(e["competitor"] == by_id[e["claim_id"]] for e in claims)
    # Each competitor's own steps end before its completion event. Their two streams may interleave.
    for competitor in ("Fernly", "Helpwave"):
        own = [i for i, event in enumerate(events) if event["competitor"] == competitor]
        done = [i for i in own if events[i]["step"] == "competitor_done"]
        assert done == [max(own)]


def test_a_competitor_the_runs_limit_skips_says_why_it_was_not_checked(
    settings: Settings, fake_web: FakeWeb, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(("record_claim", {**PRICE, "quote": PRICING_QUOTE})),
        proposal=tool_turns(
            [("search_web", {"query": "support"})],
            [("propose_competitors", {"product_tags": ["does:customer support"], "competitors": []})],
        ),
    )
    # Proposing uses 2 tool calls, recording Fernly's price the 3rd: Helpwave is never read.
    limited = replace(with_fake_tavily(settings, fake_web, []), run_limits=RunLimits(max_tool_calls=3))
    with TestClient(create_app(limited)) as client:
        proposed = propose(client)
        competitors = [
            {"name": "Fernly", "pricing_url": PRICING_URL},
            {"name": "Helpwave", "pricing_url": "https://helpwave.example/pricing"},
        ]
        run = confirm(client, proposed["id"], competitors)
        events, _ = read_progress(client, run["id"])

    helpwave = [(e["step"], e["caption"]) for e in events if e["competitor"] == "Helpwave"]
    assert helpwave[-1] == ("competitor_done", "Not checked: tool call limit reached")
    assert ("tool_start", "Opening helpwave.example/pricing") not in helpwave


class _FlakyDatabase(Database):
    """A database whose first `failures` connections fail."""

    def __init__(self, url: str, failures: int) -> None:
        super().__init__(url)
        self.failures = failures

    @contextmanager
    def connect(self) -> Iterator[Any]:
        if self.failures:
            self.failures -= 1
            raise OSError("the database is away")
        with super().connect() as conn:
            yield conn


def test_a_step_number_is_never_used_twice_even_when_the_steps_so_far_cannot_be_read(
    database_url: str,
) -> None:
    db = Database(database_url)
    db.init_schema()
    run_id = str(uuid.uuid4())
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO runs (id, session_id, product_description, status) VALUES (%s, 's', 'p', 'running')",
            (run_id,),
        )
    proposal = progress.ToolSteps(db, run_id)
    for n in range(2):
        proposal.started(f"p{n}", "search_web", {"query": "x"})
        proposal.done(f"p{n}", "search_web", {"query": "x"}, "[]")

    # Reading the steps so far fails once: that step is left out, rather than numbered 1 again.
    search = progress.ToolSteps(_FlakyDatabase(database_url, failures=1), run_id)
    fernly = search.for_competitor("Fernly")
    fernly.started("a", "read_page", {"url": "https://fernly.example/faq"})
    fernly.done("a", "read_page", {}, "{}")
    fernly.started("b", "record_claim", {})
    search.for_competitor("Helpwave").started("c", "record_claim", {})  # shares the numbering

    events = progress.events_after(db, run_id, 0)
    assert [(e["tool_call"], e["step"], e["competitor"]) for e in events] == [
        (1, "tool_start", None),
        (1, "tool_done", None),
        (2, "tool_start", None),
        (2, "tool_done", None),
        (3, "tool_start", "Fernly"),
        (4, "tool_start", "Helpwave"),
    ]


def test_the_main_agents_other_tools_have_plain_captions() -> None:
    assert progress.tool_caption("record_claim", {"value_text": "x"}) == "Recording a fact"
    assert progress.tool_caption("ask_founder", {"question": "x"}) == "Asking you a question"
    assert progress.tool_caption("delegate_task", {"goal": "x"}) == "Handing facts to the evaluator agent"
    assert progress.tool_caption("check_support", {"claim_id": 1}) == "Checking a fact against its saved page"
    assert progress.tool_caption("relay_question", {}) == "Passing on a question for you"
    assert progress.reading_caption("https://www.x.com/p?k=v") == "Reading x.com/p"
    assert progress.opening_caption("https://www.x.com/p?k=v") == "Opening x.com/p"
