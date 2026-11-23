"""Run seam: run limits (time, tool calls, search rounds) and what each run records (ticket #8)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from pricing_agent.agent import _ensure_hermes
from pricing_agent.app import create_app
from pricing_agent.limits import RunBudget, RunLimits
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_HTML,
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    Pages,
    is_evaluator_request,
    main_and_evaluator,
    pricing_page_and_model,
    record_claim_then_stop,
    tool_call,
)
from tests.conftest import start_run as _run


def test_a_run_records_its_run_time_tool_calls_rounds_per_claim_and_direction_questions(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    records = run["records"]
    # The main agent's record_claim, the evaluator agent's spawn and its check_support.
    assert records["tool_calls"] == 3
    assert 0 < records["run_seconds"] < 120
    assert records["direction_questions"] == 0
    assert records["limit_reached"] is None
    [claim] = run["claims"]
    assert claim["rounds_used"] == 1


def test_a_run_that_reaches_its_tool_call_limit_stops_and_unfinished_claims_are_unknown(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, stuck: threading.Event
) -> None:
    """A main agent that never stops recording claims is cut off by code at the tool call limit."""
    pages.add(PRICING_URL, PRICING_HTML)

    def main(body: dict) -> dict:
        n = sum(1 for m in body["messages"] if m.get("role") == "tool")
        claim = {
            "company": "Fernly",
            "plan": f"Plan {n}",
            "kind": "price",
            "value_text": "$49",
            "quote": "$49",
        }
        return {"tool_calls": [tool_call("record_claim", claim)]}

    def evaluator(body: dict) -> dict:
        stuck.wait(60)  # still busy at the limit, so only the main agent's calls count here
        return {"content": "Too late."}

    fake_llm.script = main_and_evaluator(main, evaluator)
    limited = replace(settings, run_limits=RunLimits(max_tool_calls=3))
    with TestClient(create_app(limited)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    # Plan 0's record_claim and spawn, then Plan 1's record_claim; Plan 1's spawn is refused.
    assert run["records"]["tool_calls"] == 3
    assert run["records"]["limit_reached"] == "Tool call limit reached"
    assert [c["plan"] for c in run["claims"]] == ["Plan 0", "Plan 1"]
    assert {(c["label"], c["reason"]) for c in run["claims"]} == {("unknown", "Tool call limit reached")}


def test_each_evaluator_agent_spawn_counts_toward_the_tool_call_limit(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """With one tool call left after record_claim, the spawn is refused: no evaluator agent starts."""
    pricing_page_and_model(pages, fake_llm)
    limited = replace(settings, run_limits=RunLimits(max_tool_calls=1))
    with TestClient(create_app(limited)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    assert run["records"]["tool_calls"] == 1
    assert run["records"]["limit_reached"] == "Tool call limit reached"
    [claim] = run["claims"]
    assert (claim["label"], claim["reason"]) == ("unknown", "Tool call limit reached")
    assert not any(is_evaluator_request(r) for r in fake_llm.requests)


def test_knowledge_base_searches_count_toward_the_tool_call_limit_and_are_refused_after_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = lambda body: {"tool_calls": [tool_call("search_knowledge_base", {"query": "support"})]}
    limited = replace(settings, run_limits=RunLimits(max_tool_calls=2))
    with TestClient(create_app(limited)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    assert run["records"]["tool_calls"] == 2
    # Only a refused third call reaches the limit.
    assert run["records"]["limit_reached"] == "Tool call limit reached"
    replies = [m["content"] for r in fake_llm.requests for m in r["messages"] if m.get("role") == "tool"]
    assert any("companies" in reply for reply in replies)


@pytest.fixture
def stuck() -> Iterator[threading.Event]:
    """Model replies that never come in time: a script waits on this until the test ends."""
    release = threading.Event()
    yield release
    release.set()


@pytest.fixture
def hermes_loaded(settings: Settings) -> None:
    """Load Hermes before the run starts, so its one-off import time does not count against a short limit."""
    _ensure_hermes(str(settings.hermes_home))
    import run_agent  # noqa: F401


def test_a_run_that_reaches_its_time_limit_returns_what_it_has_and_unfinished_claims_are_unknown(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, stuck: threading.Event, hermes_loaded: None
) -> None:
    """The main agent records a claim and then hangs; the evaluator agent hangs too. At the time limit the
    run ends anyway, and the claim nobody finished is unknown with the reason."""
    pages.add(PRICING_URL, PRICING_HTML)
    record = record_claim_then_stop(
        company="Fernly", plan="Pro", kind="price", value_text="$49 per seat / month", quote=PRICING_QUOTE
    )

    def main(body: dict) -> dict:
        if any(m.get("role") == "tool" for m in body["messages"]):
            stuck.wait(60)
        return record(body)

    def evaluator(body: dict) -> dict:
        stuck.wait(60)
        return {"content": "Too late."}

    fake_llm.script = main_and_evaluator(main, evaluator)
    limit = 15
    limited = replace(settings, run_limits=RunLimits(max_seconds=limit))
    with TestClient(create_app(limited)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    assert run["records"]["limit_reached"] == "Time limit reached"
    assert limit <= run["records"]["run_seconds"] < limit + 5
    [claim] = run["claims"]
    assert claim["plan"] == "Pro"
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Time limit reached"


def test_a_run_that_reaches_its_time_limit_before_any_claim_gives_an_unknown_price_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, stuck: threading.Event, hermes_loaded: None
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)

    def hangs(body: dict) -> dict:
        stuck.wait(60)
        return {"content": "Too late."}

    fake_llm.script = hangs
    limited = replace(settings, run_limits=RunLimits(max_seconds=3))
    with TestClient(create_app(limited)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    [claim] = run["claims"]
    assert claim["company"] == "fernly.example"
    assert claim["kind"] == "price"
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Time limit reached"


def test_a_second_run_on_the_same_competitor_creates_new_claims_and_keeps_the_first_runs_claims(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        first = _run(client)
        second = _run(client)
        first_again = client.get(f"/api/runs/{first['id']}").json()

    assert second["id"] != first["id"]
    [old], [new] = first["claims"], second["claims"]
    assert new["id"] != old["id"]
    assert new["value_text"] == old["value_text"] == "$49 per seat / month"
    assert first_again["claims"] == first["claims"]


def test_a_claim_gets_at_most_three_search_rounds() -> None:
    """The round cap, below the Run seam until a run can search again for a claim (tickets #6 and #9)."""
    budget = RunBudget(RunLimits())
    assert [budget.use_round(7) for _ in range(4)] == [True, True, True, False]
    assert budget.rounds_used(7) == 3
    assert budget.use_round(8) is True


def test_a_budget_lets_a_claim_be_sent_back_once_and_each_claim_has_its_own_count() -> None:
    budget = RunBudget(RunLimits())

    assert budget.send_back(1) is True
    assert budget.send_back(1) is False
    assert budget.send_back(1) is False
    assert budget.send_back(2) is True
