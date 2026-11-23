"""Which real providers run, in which order, built from the server's environment. Keys never leave it.

Fetch chain: plain fetch, then Scrapfly (SCRAPFLY_API_KEY) once for a bot check; see fetching.py.
Search chain: Tavily (TAVILY_API_KEY), then Hermes' keyless search.

LLM chain: an optional custom endpoint (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL), then Groq, then OpenRouter
`:free` models. Each link is used only when its key is set. NVIDIA's API catalog is left out of the default
chain: its free status is unverified (see docs/ai-disclosure.md); it can still be set as the custom endpoint.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from pricing_agent.providers import LLMConfig
from pricing_agent.search import TAVILY_ENDPOINT, HermesKeylessSearch, SearchChain, Searcher, TavilySearch


@dataclass(frozen=True)
class _Hosted:
    name: str
    base_url: str
    key_var: str
    model_var: str
    default_model: str


GROQ = _Hosted("Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY", "GROQ_MODEL", "openai/gpt-oss-120b")
OPENROUTER = _Hosted(
    "OpenRouter",
    "https://openrouter.ai/api/v1",
    "OPENROUTER_API_KEY",
    "OPENROUTER_MODEL",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
)


def search_chain_from_env(env: Mapping[str, str]) -> SearchChain:
    """Tavily when TAVILY_API_KEY is set, then Hermes' keyless search, which needs no key."""
    chain = search_chain(env.get("TAVILY_API_KEY") or None, keyless=True)
    if chain is None:  # cannot happen: keyless search is always on here
        raise RuntimeError("No search provider")
    return chain


def search_chain(
    tavily_key: str | None, tavily_url: str = TAVILY_ENDPOINT, *, keyless: bool
) -> SearchChain | None:
    """Tavily when its key is set, then Hermes' keyless search when on; None when neither is."""
    providers: list[Searcher] = [TavilySearch(tavily_key, tavily_url)] if tavily_key else []
    if keyless:
        providers.append(HermesKeylessSearch())
    return SearchChain(providers) if providers else None


def llm_chain_from_env(env: Mapping[str, str]) -> list[LLMConfig]:
    """The LLM providers in fallback order. Raises when none is configured, or a model would not be free."""
    chain: list[LLMConfig] = []
    if env.get("LLM_BASE_URL") and env.get("LLM_API_KEY") and env.get("LLM_MODEL"):
        chain.append(
            LLMConfig(env["LLM_BASE_URL"], env["LLM_API_KEY"], env["LLM_MODEL"], env.get("LLM_NAME") or "LLM")
        )
    for hosted in (GROQ, OPENROUTER):
        if key := env.get(hosted.key_var):
            chain.append(
                LLMConfig(
                    hosted.base_url, key, env.get(hosted.model_var) or hosted.default_model, hosted.name
                )
            )
    for link in chain:
        if link.name == OPENROUTER.name and not link.model.endswith(":free"):
            raise RuntimeError(
                "OPENROUTER_MODEL must be a `:free` model: every runtime service must be free."
            )
    if not chain:
        raise RuntimeError(
            "Set GROQ_API_KEY or OPENROUTER_API_KEY, or LLM_BASE_URL, LLM_API_KEY and LLM_MODEL."
        )
    return chain
