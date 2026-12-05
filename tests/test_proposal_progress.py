"""Live progress while the main agent proposes competitors (ticket #32), through the Run seam.

Each tool call of the main agent is one step with a plain caption, written to Postgres as a run-level progress
event (no claim) and streamed over the same SSE stream as the price search's progress."""

from __future__ import annotations

import json
import threading
from dataclasses import replace
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from pricing_agent import progress
from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import (
    FakeLLM,
    FakeWeb,
    Script,
    kb_company,
    propose,
    read_progress,
    serve,
    tool_turns,
    wait_for,
    with_fake_tavily,
    write_seed,
)

TAGS = ["does:customer support"]
HIT = {"title": "Replydesk", "url": "https://www.replydesk.example/", "content": "x"}
PROPOSE = ("propose_competitors", {"product_tags": TAGS, "competitors": [{"kb_id": "fernly"}]})


def _settings(settings: Settings, tmp_path: Path, fake_web: FakeWeb) -> Settings:
    seed = write_seed(tmp_path, [kb_company("fernly", "Fernly", TAGS)])
    return with_fake_tavily(replace(settings, knowledge_seed=seed), fake_web, [HIT])


def _steps(events: list[dict]) -> list[tuple[str, int, str]]:
    return [(e["step"], e["tool_call"], e["caption"]) for e in events]


def test_each_tool_call_of_the_proposal_is_one_step_with_a_plain_caption_in_order(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    fake_llm.script = tool_turns(
        [("search_knowledge_base", {"query": "support agent", "tags": ["customer:SMB"]})],
        [("search_web", {"query": "AI support agent pricing"})],
        [PROPOSE],
    )
    with TestClient(create_app(_settings(settings, tmp_path, fake_web))) as client:
        run = propose(client)
        events, end = read_progress(client, run["id"])

    assert end == {"status": "awaiting_confirmation"}
    assert _steps(events) == [
        ("tool_start", 1, "Searching the company directory: support agent"),
        ("tool_done", 1, "Searching the company directory: support agent"),
        ("tool_start", 2, "Searching the web: AI support agent pricing"),
        ("tool_done", 2, "Searching the web: AI support agent pricing"),
        ("tool_start", 3, "Ranking competitors by the tags they share with you"),
        ("tool_done", 3, "Ranking competitors by the tags they share with you"),
    ]
    assert {e["claim_id"] for e in events} == {None}
    assert {e["agent"] for e in events} == {"main"}
    for e in events:  # never a raw tool name or JSON
        assert "_" not in e["caption"] and "{" not in e["caption"], e["caption"]
    assert run["started_at"] <= events[0]["at"]  # the page's timer counts from the run's start


def test_a_tool_call_that_fails_ends_as_failed_not_done(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    # Hermes calls tool_complete_callback on an error too; our tools answer {"error": ...}.
    fake_llm.script = tool_turns([("search_web", {"query": " "})], [PROPOSE])
    with TestClient(create_app(_settings(settings, tmp_path, fake_web))) as client:
        events, _ = read_progress(client, propose(client)["id"])

    assert [(e["step"], e["tool_call"]) for e in events] == [
        ("tool_start", 1),
        ("tool_failed", 1),
        ("tool_start", 2),
        ("tool_done", 2),
    ]


def test_parallel_calls_each_get_their_own_step(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    fake_llm.script = tool_turns(
        [("search_knowledge_base", {"query": "chat"}), ("search_web", {"query": "chat agent"})], [PROPOSE]
    )
    with TestClient(create_app(_settings(settings, tmp_path, fake_web))) as client:
        events, _ = read_progress(client, propose(client)["id"])

    started = {e["tool_call"]: e["caption"] for e in events if e["step"] == "tool_start"}
    done = {e["tool_call"]: e["caption"] for e in events if e["step"] == "tool_done"}
    assert started == done
    assert sorted(started.values()) == [
        "Ranking competitors by the tags they share with you",
        "Searching the company directory: chat",
        "Searching the web: chat agent",
    ]


def test_captions_never_show_a_key_or_a_url_query_string(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    fake_llm.script = tool_turns(
        [("search_web", {"query": "https://www.bolddesk.com/pricing?api_key=abc123secret&ref=x#plans"})],
        [("search_web", {"query": "pricing sk-or-v1-9f8e7d6c5b4a39281706f5e4d3c2b1a0 tidio"})],
        [PROPOSE],
    )
    with TestClient(create_app(_settings(settings, tmp_path, fake_web))) as client:
        events, _ = read_progress(client, propose(client)["id"])

    captions = [e["caption"] for e in events if e["step"] == "tool_start"]
    assert captions[:2] == [
        "Searching the web: bolddesk.com/pricing",
        "Searching the web: pricing … tidio",
    ]


def test_a_reload_during_the_proposal_shows_the_steps_so_far(
    settings: Settings, tmp_path: Path, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    release = threading.Event()
    turns = tool_turns(
        [("search_knowledge_base", {"query": "support"})], [("search_web", {"query": "help desk"})], [PROPOSE]
    )

    def held(body: dict) -> dict:
        """The model thinks about its proposal until the test has looked at the page."""
        reply = turns(body)
        if "propose_competitors" in json.dumps(reply):
            release.wait(30)
        return reply

    script: Script = held
    fake_llm.script = script
    with (
        serve(create_app(_settings(settings, tmp_path, fake_web))) as base,
        httpx.Client(base_url=base) as client,
    ):
        res = client.post("/api/runs", json={"product_description": "AI support agent for SaaS"})
        run_id = res.json()["id"]
        try:
            events, _ = read_progress(client, run_id, stop_after=4)
            assert client.get(f"/api/runs/{run_id}").json()["status"] == "proposing"
        finally:
            release.set()
        wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "proposing")

    assert [(e["step"], e["caption"]) for e in events] == [
        ("tool_start", "Searching the company directory: support"),
        ("tool_done", "Searching the company directory: support"),
        ("tool_start", "Searching the web: help desk"),
        ("tool_done", "Searching the web: help desk"),
    ]


def test_a_page_caption_shows_the_host_and_path_without_its_query_string_or_a_key_in_the_path() -> None:
    assert progress.tool_caption("read_page", {"url": "https://www.x.com/p?k=v#top"}) == "Opening x.com/p"
    key = "sk-or-v1-9f8e7d6c5b4a39281706f5e4d3c2b1a0"
    assert progress.tool_caption("read_page", {"url": f"https://x.com/{key}/p"}) == "Opening x.com/…/p"
    assert (
        progress.tool_caption("search_web", {"query": f"x.com/{key}/pricing"})
        == "Searching the web: x.com/…/pricing"
    )
