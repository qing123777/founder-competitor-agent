"""Providers seam: the search chain (Tavily, then Hermes' keyless search) falls back in order."""

from __future__ import annotations

import json

import pytest

from pricing_agent.search import SearchChain, SearchError, SearchHit, TavilySearch
from tests.conftest import FakeWeb

HITS = [SearchHit(title="Fernly pricing", url="https://fernly.example/pricing", snippet="Pro $49")]


class FakeSearch:
    def __init__(self, name: str, hits: list[SearchHit] | None = None) -> None:
        self.name = name
        self.hits = hits
        self.queries: list[str] = []

    def search(self, query: str, limit: int) -> list[SearchHit]:
        self.queries.append(query)
        if self.hits is None:
            raise SearchError(f"{self.name} is down")
        return self.hits


def _tavily(web: FakeWeb, status: int, body: object) -> TavilySearch:
    web.add("/search", json.dumps(body), status=status, content_type="application/json")
    return TavilySearch("tvly-test-key", endpoint=web.base_url + "/search")


def test_tavily_results_come_back_as_hits_with_its_ai_answer_off(fake_web: FakeWeb) -> None:
    tavily = _tavily(
        fake_web, 200, {"results": [{"title": "Fernly pricing", "url": HITS[0].url, "content": "Pro $49"}]}
    )

    result = SearchChain([tavily]).search("Fernly pricing", limit=3)

    assert result.hits == HITS
    [(_, _, body)] = fake_web.calls_to("/search")
    assert json.loads(body)["include_answer"] is False


def test_when_tavily_runs_out_of_credits_hermes_keyless_search_answers_and_the_switch_is_logged(
    fake_web: FakeWeb,
) -> None:
    keyless = FakeSearch("Hermes keyless search", HITS)
    result = SearchChain([_tavily(fake_web, 432, {"detail": {"error": "limit"}}), keyless]).search(
        "Fernly", 5
    )

    assert result.hits == HITS
    [switch] = result.switches
    assert (switch.kind, switch.from_provider, switch.to_provider) == (
        "search",
        "Tavily",
        "Hermes keyless search",
    )
    assert "credits" in switch.reason
    assert "tvly-test-key" not in switch.reason


def test_when_every_search_provider_fails_the_error_says_why(fake_web: FakeWeb) -> None:
    chain = SearchChain([_tavily(fake_web, 500, {}), FakeSearch("Hermes keyless search")])

    with pytest.raises(SearchError) as failed:
        chain.search("Fernly", 5)

    assert "every search provider failed" in failed.value.reason
    assert [s.to_provider for s in failed.value.switches] == ["Hermes keyless search", "none left"]
