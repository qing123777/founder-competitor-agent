"""Scope gate (owner, 2026-12-15; ADR 0010): before any web search, one model call asks whether the
description is an AI agent product. Outside scope ends the proposal with the "Outside what I cover" page and
no search; when the call fails, the run goes on to the search (fail open)."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.providers import LLMConfig
from pricing_agent.scope_gate import outside_scope_note, parse_verdict
from pricing_agent.settings import Settings
from tests.conftest import (
    FakeLLM,
    FakeWeb,
    gate_answers,
    propose,
    search_hits,
    web_company,
    web_proposal,
    with_fake_tavily,
)

SUPPORT = ["does:customer support", "customer:small businesses", "pricing_unit:conversation"]
TIDIO = web_company("Tidio", SUPPORT, what="AI customer service chatbot")


@pytest.fixture
def searching(settings: Settings, fake_web: FakeWeb) -> Settings:
    return with_fake_tavily(settings, fake_web, search_hits([TIDIO]))


def _searches(fake_web: FakeWeb) -> int:
    return len(fake_web.calls_to("/search"))


@pytest.mark.parametrize(
    "description",
    ["A bakery in Paris selling croissants", "pancake recipe", "asdkjh qwpoe zzxv"],
)
def test_a_description_that_is_not_an_ai_agent_product_ends_before_any_search(
    searching: Settings, fake_llm: FakeLLM, fake_web: FakeWeb, description: str
) -> None:
    fake_llm.scope_gate = gate_answers(False, "not software")
    fake_llm.script = web_proposal(SUPPORT, [TIDIO])
    with TestClient(create_app(searching)) as client:
        run = propose(client, description)

    assert len(fake_llm.gate_requests) == 1
    assert description in json.dumps(fake_llm.gate_requests[0]["messages"])
    assert fake_llm.requests == [], "the main agent never started"
    assert _searches(fake_web) == 0, "no web search ran"
    proposal = run["proposal"]
    assert proposal["outside_scope"] is True
    assert proposal["competitors"] == [] and proposal["alternatives"] == []
    assert proposal["note"] == outside_scope_note(description, "not software")
    assert f'"{description}"' in proposal["note"]
    assert "Why: not software." in proposal["note"], "the founder sees the model's reason"
    assert "no search was run" in proposal["note"]
    assert run["status"] == "awaiting_confirmation"
    # The gate's model request counts to the run like any other (#43).
    assert sum(m["calls"] for m in run["usage"]["models"]) == 1


def test_history_marks_a_run_the_gate_stopped_as_outside_scope(settings: Settings, fake_llm: FakeLLM) -> None:
    fake_llm.scope_gate = gate_answers(False)
    with TestClient(create_app(settings)) as client:
        propose(client, "pancake recipe")
        listed = client.get("/api/runs").json()["runs"]

    assert listed[0]["outside_scope"] is True


def test_a_description_with_no_words_is_outside_scope_without_asking_the_model(
    settings: Settings, fake_llm: FakeLLM
) -> None:
    with TestClient(create_app(settings)) as client:
        run = propose(client, "  !!! 123 ?? ")

    assert fake_llm.gate_requests == [] and fake_llm.requests == []
    assert run["proposal"]["outside_scope"] is True
    assert run["proposal"]["note"] == outside_scope_note("  !!! 123 ?? ", "no words in the description")


@pytest.mark.parametrize(
    "description",
    [
        "An AI support agent for SaaS companies, priced per conversation",
        "investment AI agent for retail investors, subscription",
    ],
)
def test_an_ai_agent_product_passes_the_gate_and_the_search_runs(
    searching: Settings, fake_llm: FakeLLM, fake_web: FakeWeb, description: str
) -> None:
    fake_llm.scope_gate = gate_answers(True, "an AI agent")
    fake_llm.script = web_proposal(SUPPORT, [TIDIO])
    with TestClient(create_app(searching)) as client:
        run = propose(client, description)

    assert len(fake_llm.gate_requests) == 1
    assert _searches(fake_web) == 1
    assert run["proposal"]["outside_scope"] is False
    assert [c["name"] for c in run["proposal"]["competitors"]] == ["Tidio"]


@pytest.mark.parametrize(
    "gate",
    [
        lambda body: {"fail_status": 503},  # the provider is down
        lambda body: {"content": "I think so, probably."},  # no JSON answer
        lambda body: {"content": json.dumps({"in_scope": "maybe"})},  # not a yes or no
    ],
    ids=["model error", "no json", "not a boolean"],
)
def test_when_the_gate_cannot_answer_the_search_still_runs(
    searching: Settings, fake_llm: FakeLLM, fake_web: FakeWeb, gate
) -> None:
    fake_llm.scope_gate = gate
    fake_llm.script = web_proposal(SUPPORT, [TIDIO])
    with TestClient(create_app(searching)) as client:
        run = propose(client, "A bakery in Paris selling croissants")

    assert len(fake_llm.gate_requests) == 1
    assert _searches(fake_web) == 1, "fail open: the main agent searched as before"
    assert run["proposal"]["outside_scope"] is False
    assert [c["name"] for c in run["proposal"]["competitors"]] == ["Tidio"]


def test_the_gate_moves_down_the_llm_chain_like_the_agents(
    searching: Settings, fake_llm: FakeLLM, backup_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    fake_llm.scope_gate = lambda body: {"fail_status": 503}
    backup_llm.scope_gate = gate_answers(False)
    backup = LLMConfig(backup_llm.base_url, "backup-key-not-real", "backup-model", "Backup LLM")
    settings = replace(searching, llm_fallbacks=(backup,))
    with TestClient(create_app(settings)) as client:
        run = propose(client, "pancake recipe")

    assert len(backup_llm.gate_requests) == 1
    assert _searches(fake_web) == 0
    assert run["proposal"]["outside_scope"] is True


def test_the_verdict_is_read_from_the_last_json_object_in_the_reply() -> None:
    assert parse_verdict('{"in_scope": false, "reason": "a bakery"}') == (False, "a bakery")
    assert parse_verdict('<think>maybe {"x": 1}</think>\n```json\n{"in_scope": true}\n```') == (True, "")
    assert parse_verdict("yes") is None
    assert parse_verdict('{"in_scope": "no"}') is None


def test_the_note_echoes_a_short_part_of_the_description() -> None:
    long = "A family bakery " * 20
    note = outside_scope_note(long)
    assert note.startswith('Scout compares pricing for AI agent products. "A family bakery A family')
    assert "…" in note and len(note) < 400
    blank = outside_scope_note("   ")
    assert blank.startswith("Scout compares pricing for AI agent products. Your description")


def test_the_reason_is_shown_as_one_short_line() -> None:
    """The reason is the model's text: one line, capped, so a long or odd reply cannot fill the page."""
    note = outside_scope_note("pancake recipe", "  A recipe,\nnot software.  ")
    assert "Why: A recipe, not software. If an AI" in note
    long = outside_scope_note("pancake recipe", "word " * 100)
    assert len(long.split("Why: ")[1].split(". If an AI")[0]) <= 121
    assert "Why:" not in outside_scope_note("pancake recipe", "")
    assert "Why:" not in outside_scope_note("pancake recipe")
