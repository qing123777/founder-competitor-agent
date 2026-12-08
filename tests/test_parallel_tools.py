"""Run seam: the main agent's read-only tools run at the same time when it calls several in one turn.

Each test makes the provider behind the tool wait until two calls are inside it at once: if Hermes ran the
calls one after another, the wait would time out and the call would fail."""

from __future__ import annotations

import json
import threading
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.knowledge import KnowledgeBase
from pricing_agent.providers import FetchedPage, SavedPageFetcher
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_HTML,
    PRICING_URL,
    FakeLLM,
    Pages,
    is_page_reader_request,
    kb_company,
    main_and_evaluator,
    propose,
    start_run,
    tool_turns,
    write_seed,
)

FAQ = "https://fernly.example/faq"
REVIEW = "https://reviews.example/fernly"


def _tool_results(fake_llm: FakeLLM) -> list[dict]:
    """The tool results in the main agent's last request (page readers have their own requests)."""
    last = [r for r in fake_llm.requests if not is_page_reader_request(r)][-1]["messages"]
    return [json.loads(m["content"]) for m in last if m.get("role") == "tool"]


def test_the_main_agent_reads_several_pages_at_once_and_each_page_is_saved_once(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, monkeypatch: pytest.MonkeyPatch
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(FAQ, "<p>Seats can be added any time.</p>")
    pages.add(REVIEW, "<p>Fernly Pro costs $49 per seat.</p>")
    together = threading.Barrier(2, timeout=10)
    fetched: Counter[str] = Counter()
    fetch = SavedPageFetcher.fetch

    def fetch_together(self: SavedPageFetcher, url: str) -> FetchedPage:
        fetched[url] += 1
        if url in (FAQ, REVIEW) and fetched[url] == 1:
            together.wait()  # both pages are being read at the same time
        return fetch(self, url)

    monkeypatch.setattr(SavedPageFetcher, "fetch", fetch_together)
    # Hermes drops a repeat of an identical call within a turn, so the second FAQ read differs by an extra
    # argument the tool ignores: it is still the same page, read at the same time.
    fake_llm.script = main_and_evaluator(
        tool_turns(
            [
                ("read_page", {"url": FAQ}),
                ("read_page", {"url": REVIEW}),
                ("read_page", {"url": FAQ, "why": "seat limits"}),
            ]
        )
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    assert run["status"] == "done", run
    results = _tool_results(fake_llm)
    assert [r.get("url") for r in results] == [FAQ, REVIEW, FAQ]
    assert all("claims_recorded" in r for r in results), results  # each page went to a page reader
    assert fetched[FAQ] == 1, "a page read twice at once is fetched and saved once"
    assert run["records"]["tool_calls"] == 3


def test_the_main_agent_searches_the_knowledge_base_several_times_at_once(
    settings: Settings, fake_llm: FakeLLM, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed = write_seed(tmp_path, [kb_company("tidio", "Tidio", ["does:customer support"])])
    together = threading.Barrier(2, timeout=10)
    search = KnowledgeBase.search

    def search_together(self: KnowledgeBase, query: str = "", tags=()) -> list[dict]:  # noqa: ANN001
        if query:  # the main agent's searches, not the run's own read of every company
            together.wait()
        return search(self, query, tags)

    monkeypatch.setattr(KnowledgeBase, "search", search_together)
    fake_llm.script = tool_turns(
        [("search_knowledge_base", {"query": "support"}), ("search_knowledge_base", {"query": "chat"})],
        [("propose_competitors", {"product_tags": ["does:customer support"], "competitors": []})],
    )
    with TestClient(create_app(replace(settings, knowledge_seed=seed))) as client:
        run = propose(client)

    first_turn = [m for m in fake_llm.requests[1]["messages"] if m.get("role") == "tool"]
    assert [list(json.loads(m["content"])) for m in first_turn] == [["companies"], ["companies"]]
    assert [c["name"] for c in run["proposal"]["competitors"]] == ["Tidio"]
    assert run["records"]["tool_calls"] == 3
