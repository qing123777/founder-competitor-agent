"""Manual smoke test against the real free providers. Skipped unless SMOKE_REAL_PROVIDERS=1.

Uses real keys from the environment and real quota, so it never runs in CI or the check command:
    SMOKE_REAL_PROVIDERS=1 GROQ_API_KEY=... OPENROUTER_API_KEY=... TAVILY_API_KEY=... SCRAPFLY_API_KEY=... \
        uv run pytest tests/test_smoke_real_providers.py -s
Each provider is skipped when its key is not set. Never paste keys into the repo or a shared log.
"""

from __future__ import annotations

import os

import httpx
import pytest

from pricing_agent.currency import FRANKFURTER_ENDPOINT
from pricing_agent.fetching import LiveFetcher, Scrapfly
from pricing_agent.pages import html_to_markdown
from pricing_agent.provider_config import llm_chain_from_env
from pricing_agent.search import HermesKeylessSearch, TavilySearch

pytestmark = pytest.mark.skipif(
    os.environ.get("SMOKE_REAL_PROVIDERS") != "1", reason="manual smoke test: set SMOKE_REAL_PROVIDERS=1"
)

PAGE = "https://example.com/"


def _chain() -> list:
    try:
        return llm_chain_from_env(os.environ)
    except RuntimeError as exc:
        pytest.skip(str(exc))


def test_each_configured_llm_answers() -> None:
    for link in _chain():
        res = httpx.post(
            f"{link.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {link.api_key}"},
            json={"model": link.model, "messages": [{"role": "user", "content": "Reply with the word ok."}]},
            timeout=60,
        )
        assert res.status_code == 200, f"{link.name}: HTTP {res.status_code}"
        print(link.name, "->", res.json()["choices"][0]["message"]["content"][:40])


def test_tavily_search() -> None:
    key = os.environ.get("TAVILY_API_KEY") or pytest.skip("TAVILY_API_KEY not set")
    hits = TavilySearch(key).search("Intercom Fin pricing", 3)
    assert hits and all(h.url.startswith("http") for h in hits)


def test_hermes_keyless_search() -> None:
    hits = HermesKeylessSearch().search("Intercom Fin pricing", 3)
    assert hits


def test_plain_fetch_saves_markdown() -> None:
    page = LiveFetcher().fetch(PAGE)
    assert "documentation examples" in html_to_markdown(page.html)  # example.com dropped its heading in 2026


def test_scrapfly_fetch() -> None:
    key = os.environ.get("SCRAPFLY_API_KEY") or pytest.skip("SCRAPFLY_API_KEY not set")
    res = Scrapfly(key).get(PAGE)
    assert "Example Domain" in res.html


def test_frankfurter_rates() -> None:
    res = httpx.get(f"{FRANKFURTER_ENDPOINT}/latest", params={"base": "EUR"}, timeout=10)
    res.raise_for_status()
    body = res.json()
    assert body["base"] == "EUR" and "USD" in body["rates"] and "MYR" in body["rates"]
