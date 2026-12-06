"""Web search, used only to choose which pages to open (claims come only from saved pages).

Chain: Tavily (free tier, AI answer off), then Hermes' keyless search, which itself rotates free
anonymous tiers (Exa, Parallel, Firecrawl, Keenable). The main agent uses it to propose competitors (#11).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from pricing_agent import usage
from pricing_agent.fallback import NONE_LEFT, ProviderSwitch, log_switch


@dataclass(frozen=True)
class SearchHit:
    title: str
    url: str
    snippet: str


@dataclass(frozen=True)
class SearchResult:
    hits: list[SearchHit]
    switches: tuple[ProviderSwitch, ...] = ()


class SearchError(Exception):
    """A search provider, or the whole chain, failed. `reason` never holds a key."""

    def __init__(self, reason: str, switches: tuple[ProviderSwitch, ...] = ()) -> None:
        super().__init__(reason)
        self.reason = reason
        self.switches = switches


class Searcher(Protocol):
    name: str

    def search(self, query: str, limit: int) -> list[SearchHit]: ...


TAVILY_ENDPOINT = "https://api.tavily.com/search"


class TavilySearch:
    name = "Tavily"

    def __init__(self, api_key: str, endpoint: str = TAVILY_ENDPOINT, timeout: float = 30) -> None:
        self.api_key = api_key
        self.endpoint = endpoint
        self.timeout = timeout

    def search(self, query: str, limit: int) -> list[SearchHit]:
        body = {"query": query, "max_results": limit, "search_depth": "basic", "include_answer": False}
        try:
            res = httpx.post(
                self.endpoint,
                json=body,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise SearchError(f"Tavily could not be reached ({type(exc).__name__})") from None
        if res.status_code in (432, 433):
            raise SearchError(f"Tavily free credits used up (HTTP {res.status_code})")
        if res.status_code == 429:
            raise SearchError("Tavily rate limit (HTTP 429)")
        if res.status_code != 200:
            raise SearchError(f"Tavily failed (HTTP {res.status_code})")
        try:
            rows: list[dict[str, Any]] = res.json()["results"]
            return [SearchHit(str(r["title"]), str(r["url"]), str(r.get("content") or "")) for r in rows]
        except (ValueError, KeyError, TypeError):
            raise SearchError("Tavily sent an answer we could not read") from None


class HermesKeylessSearch:
    """Hermes' built-in keyless search: free anonymous tiers, no key, rate limits unpublished."""

    name = "Hermes keyless search"

    def search(self, query: str, limit: int) -> list[SearchHit]:
        from plugins.web.keyless_mcp import search_with_failover

        try:
            result = search_with_failover("exa", query, limit)
            if not result.get("success"):
                raise SearchError(f"Hermes keyless search failed: {str(result.get('error', ''))[:200]}")
            rows = result.get("data", {}).get("web", [])
            return [
                SearchHit(str(r.get("title", "")), str(r["url"]), str(r.get("description", ""))) for r in rows
            ]
        except SearchError:
            raise
        except Exception as exc:  # any vendor failure or odd answer moves the chain on
            raise SearchError(f"Hermes keyless search failed ({type(exc).__name__})") from None


class SearchChain:
    def __init__(self, providers: Sequence[Searcher]) -> None:
        self.providers = list(providers)

    def search(self, query: str, limit: int = 5) -> SearchResult:
        switches: list[ProviderSwitch] = []
        reasons: list[str] = []
        for i, provider in enumerate(self.providers):
            usage.count_service(usage.SEARCHES)
            try:
                return SearchResult(provider.search(query, limit), tuple(switches))
            except SearchError as exc:
                reasons.append(exc.reason)
                after = self.providers[i + 1].name if i + 1 < len(self.providers) else NONE_LEFT
                switches.append(log_switch(ProviderSwitch("search", provider.name, after, exc.reason)))
        raise SearchError(
            "Search failed: every search provider failed (" + "; ".join(reasons) + ")", tuple(switches)
        )
