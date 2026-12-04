"""Run seam: a run stays under a free model provider's per-minute limit, and waits out an HTTP 429."""

from __future__ import annotations

import re
import threading
import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.llm_pace import LLMPace
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    Pages,
    evaluator_runs_the_support_check,
    first_requests_limited,
    is_evaluator_request,
    is_page_reader_request,
    main_and_evaluator,
    per_window_quota,
    pricing_page_and_model,
    start_run,
    tool_steps,
)

PLANS = ("Starter", "Pro", "Team", "Business", "Scale")
PAGE = (
    "<html><body><h1>Pricing</h1>"
    + "".join(
        f"<h2>{plan}</h2><p>{plan}: ${10 * (i + 1)} per seat / month</p>" for i, plan in enumerate(PLANS)
    )
    + "</body></html>"
)


def five_price_claims(pages: Pages) -> tuple[tuple[str, dict], ...]:
    pages.add(PRICING_URL, PAGE)
    return tuple(
        (
            "record_claim",
            {
                "company": "Fernly",
                "plan": plan,
                "kind": "price",
                "value_text": f"${10 * (i + 1)} per seat / month",
                "quote": f"{plan}: ${10 * (i + 1)} per seat / month",
            },
        )
        for i, plan in enumerate(PLANS)
    )


def test_a_run_stays_under_the_providers_per_minute_limit_and_checks_every_claim(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """Five claims at once would need a dozen model requests in a few seconds; the provider allows 6 per
    2 seconds, and the run's pace is set just under it."""
    fake_llm.script = main_and_evaluator(tool_steps(*five_price_claims(pages)))
    fake_llm.rate_limit = per_window_quota(6, 2.0)
    paced = replace(settings, llm_pace=LLMPace(requests_per_window=5, window_seconds=2.0, max_evaluators=2))
    with TestClient(create_app(paced)) as client:
        run = start_run(client)

    assert run["status"] == "done", run
    assert sorted(c["plan"] for c in run["claims"]) == sorted(PLANS)
    assert {c["label"] for c in run["claims"]} == {"verified"}, run["claims"]
    assert fake_llm.rate_limited == []


def test_a_provider_that_counts_stricter_than_the_pace_gets_its_429s_waited_out(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """The pace is set above what the provider allows (4 per 2 seconds), so some requests get 429 with a
    Retry-After; each is waited out and sent again, and every claim is still checked."""
    fake_llm.script = main_and_evaluator(tool_steps(*five_price_claims(pages)))
    fake_llm.rate_limit = per_window_quota(4, 2.0)
    paced = replace(settings, llm_pace=LLMPace(requests_per_window=20, window_seconds=2.0, max_evaluators=3))
    with TestClient(create_app(paced)) as client:
        run = start_run(client)

    assert {c["label"] for c in run["claims"]} == {"verified"}, run["claims"]
    assert len(run["claims"]) == len(PLANS)
    assert fake_llm.rate_limited != []


def test_an_evaluator_agent_that_gets_http_429_waits_and_retries_instead_of_leaving_the_claim_unchecked(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """Another client of the same account used up the minute: the evaluator agent's first requests get 429,
    more times than Hermes retries on its own."""
    pricing_page_and_model(pages, fake_llm)
    fake_llm.rate_limit = first_requests_limited(4, retry_after=1, which=is_evaluator_request)
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    [claim] = run["claims"]
    assert claim["label"] == "verified", claim
    assert len(fake_llm.rate_limited) == 4


def test_no_more_evaluator_agents_run_at_once_than_the_cap(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    running: set[int] = set()
    most = [0]
    lock = threading.Lock()

    def evaluator(body: dict) -> dict:
        claim_id = int(re.findall(r"claim_id (\d+)", str(body["messages"]))[0])
        reply = evaluator_runs_the_support_check(body)
        with lock:
            if "tool_calls" in reply:
                running.add(claim_id)
                most[0] = max(most[0], len(running))
            else:
                running.discard(claim_id)
        time.sleep(0.2)  # each evaluator agent takes a moment, so they would overlap without the cap
        return reply

    fake_llm.script = main_and_evaluator(tool_steps(*five_price_claims(pages)), evaluator)
    capped = replace(settings, llm_pace=replace(settings.llm_pace, max_evaluators=2))
    with TestClient(create_app(capped)) as client:
        run = start_run(client)

    assert {c["label"] for c in run["claims"]} == {"verified"}, run["claims"]
    assert most[0] <= 2


def test_no_model_request_asks_for_a_reasoning_effort(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """Groq's free gpt-oss-120b answers HTTP 400 to `reasoning_effort: medium`, which costs every agent one
    wasted request before Hermes retries without it. So no request asks for a reasoning level at all."""
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    assert run["status"] == "done", run
    asked = [
        {key: body[key] for key in ("reasoning_effort", "reasoning") if key in body}
        for body in fake_llm.requests
    ]
    assert fake_llm.requests and asked == [{}] * len(fake_llm.requests), asked


def test_a_429_wait_is_printed_to_the_server_log(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, capsys: pytest.CaptureFixture[str]
) -> None:
    """A real run spent most of its time waiting out 429s with nothing on screen, so it looked stuck. Each
    wait is printed to the server's stderr, where uvicorn's own lines go."""
    pricing_page_and_model(pages, fake_llm)
    fake_llm.rate_limit = first_requests_limited(1, retry_after=1, which=is_evaluator_request)
    with TestClient(create_app(settings)) as client:
        start_run(client)

    assert re.search(r"HTTP 429; waiting \d+\.\ds", capsys.readouterr().err)


def test_each_model_request_carries_only_what_its_agent_needs(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A free model allows few tokens a minute, and every request resends its system prompt and tools. Hermes'
    generic blocks (its identity, steering, runtime notes) and this repo's CLAUDE.md made up most of it, and
    the evaluator agent got tools it never calls."""
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    assert run["status"] == "done", run
    evaluator = [body for body in fake_llm.requests if is_evaluator_request(body)]
    assert evaluator and len(evaluator) < len(fake_llm.requests)
    for body in fake_llm.requests:
        system = "\n".join(m["content"] for m in body["messages"] if m["role"] == "system")
        assert "Hermes" not in system and "CLAUDE.md" not in system, system[:300]
    for body in evaluator:
        assert sorted(t["function"]["name"] for t in body["tools"]) == ["check_support", "relay_question"]
    for body in fake_llm.requests:  # the main agent never calls the evaluator's tools
        if not is_evaluator_request(body):
            assert "check_support" not in {t["function"]["name"] for t in body.get("tools", [])}


def test_a_page_opened_with_read_page_is_read_in_its_own_short_conversation(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """Every page the main agent read stayed in its conversation and was sent again with each later request,
    until a real run hit HTTP 413 (request too large). A page reader now reads it alone and records its
    claims; the main agent hears only what was recorded."""
    faq = pages.add("https://fernly.example/faq", "<p>Seats are added any time. Team costs $99 per seat.</p>")
    pricing_page_and_model(pages, fake_llm)
    team = {
        "company": "Fernly",
        "plan": "Team",
        "kind": "price",
        "value_text": "$99 per seat",
        "sentences": [2],
    }
    fake_llm.script = main_and_evaluator(
        tool_steps(("read_page", {"url": faq})), reader=tool_steps(("record_claim", team))
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    [claim] = [c for c in run["claims"] if c["plan"] == "Team"]
    assert (claim["source"]["url"], claim["quote"], claim["label"]) == (
        faq,
        "Team costs $99 per seat.",
        "verified",
    )
    readers = [b for b in fake_llm.requests if is_page_reader_request(b)]
    main = [b for b in fake_llm.requests if b not in readers and not is_evaluator_request(b)]
    assert readers and "Team costs $99 per seat." in str(readers[0]["messages"])
    tool_replies = [m["content"] for m in main[-1]["messages"] if m.get("role") == "tool"]
    assert "Team costs $99 per seat." not in str(tool_replies)
    assert "$99 per seat" in str(tool_replies)  # what was recorded from it
    # A reader is sent only what it uses: record_claim, and a prompt that names no tool it lacks.
    for body in readers:
        assert [t["function"]["name"] for t in body["tools"]] == ["record_claim"]
        system = "\n".join(m["content"] for m in body["messages"] if m["role"] == "system")
        assert "read_page" not in system and "ask_founder" not in system, system
    # The main agent is told read_page records the page's claims, so it does not record them twice.
    [read_page] = [t for t in main[0]["tools"] if t["function"]["name"] == "read_page"]
    assert "records" in read_page["function"]["description"]
