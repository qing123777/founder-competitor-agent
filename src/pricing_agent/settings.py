"""App settings, read from the environment in production and built directly in tests."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from pricing_agent.currency import FRANKFURTER_ENDPOINT
from pricing_agent.fetching import SCRAPFLY_ENDPOINT, WAYBACK_ENDPOINT
from pricing_agent.limits import RunLimits
from pricing_agent.llm_pace import LLMPace
from pricing_agent.provider_config import llm_chain_from_env
from pricing_agent.providers import LLMConfig
from pricing_agent.search import TAVILY_ENDPOINT


@dataclass(frozen=True)
class Settings:
    database_url: str
    llm_base_url: str
    llm_api_key: str = field(repr=False)
    llm_model: str
    hermes_home: Path
    # Fetch provider: a folder of saved pages (index.json maps URL -> file); without it, live fetching.
    fetch_fixture_dir: Path | None = None
    web_dist: Path | None = None
    secure_cookies: bool = False
    # NLI provider: an HTTP endpoint in the Hugging Face text-classification format.
    # Unset: the support check cannot run, so no claim is verified.
    nli_url: str | None = None
    nli_api_key: str | None = field(default=None, repr=False)
    # Runs one visitor may start in 24 hours on the hosted demo (visitor_limit.py). None: no limit.
    # From the environment: RUNS_PER_VISITOR_PER_DAY.
    runs_per_visitor_per_day: int | None = None
    # Secret for the HMAC that stores a visitor's address (VISITOR_HASH_SECRET). None: a random one per start.
    visitor_hash_secret: str | None = field(default=None, repr=False)
    # Provider chains (see provider_config.py). Keys come only from the server's environment.
    llm_name: str = "LLM"
    llm_fallbacks: tuple[LLMConfig, ...] = ()
    scrapfly_api_key: str | None = field(default=None, repr=False)
    scrapfly_url: str = SCRAPFLY_ENDPOINT
    # Wayback Machine availability API, for an archived copy when a competitor's page cannot be read.
    # None: no archive lookup (tests). From the environment it is on unless WAYBACK_URL=off.
    wayback_url: str | None = None
    # Web search, for the competitor proposal: Tavily when its key is set, then Hermes' keyless search
    # (on from the environment; off by default so tests never reach the network).
    tavily_api_key: str | None = field(default=None, repr=False)
    tavily_url: str = TAVILY_ENDPOINT
    keyless_search: bool = False
    # Exchange rates for unit prices in another currency (Frankfurter, no key). None: no conversion
    # (tests). From the environment it is on unless RATES_URL=off.
    rates_url: str | None = None
    # Fixed in code (10 minutes, 100 tool calls, 3 search rounds per claim); tests pass smaller ones.
    run_limits: RunLimits = RunLimits()
    # Confirmed competitors are independent searches. Run this many at once; the per-provider request pace
    # and the run's shared limits still apply. There are at most three confirmed competitors per run.
    max_competitor_workers: int = 3
    # Before confirmation, check candidate links in parallel and run one bounded discovery expansion when
    # fewer than three answer. Off by default for directly constructed test settings; on in production.
    preflight_candidates: bool = False
    # How fast model requests go and how many evaluator agents run at once (llm_pace.py). From the
    # environment: LLM_REQUESTS_PER_MINUTE and MAX_EVALUATORS.
    llm_pace: LLMPace = LLMPace()

    @classmethod
    def from_env(cls) -> Settings:
        def need(name: str) -> str:
            value = os.environ.get(name)
            if not value:
                raise RuntimeError(f"Set the {name} environment variable.")
            return value

        fixtures = os.environ.get("FETCH_FIXTURE_DIR")
        dist = os.environ.get("WEB_DIST", "web/dist")
        first, *fallbacks = llm_chain_from_env(os.environ)
        wayback = os.environ.get("WAYBACK_URL") or WAYBACK_ENDPOINT
        rates = os.environ.get("RATES_URL") or FRANKFURTER_ENDPOINT
        default = LLMPace()
        pace = LLMPace(
            requests_per_window=int(os.environ.get("LLM_REQUESTS_PER_MINUTE") or default.requests_per_window),
            max_evaluators=int(os.environ.get("MAX_EVALUATORS") or default.max_evaluators),
        )
        return cls(
            database_url=need("DATABASE_URL"),
            llm_base_url=first.base_url,
            llm_api_key=first.api_key,
            llm_model=first.model,
            llm_name=first.name,
            llm_fallbacks=tuple(fallbacks),
            scrapfly_api_key=os.environ.get("SCRAPFLY_API_KEY") or None,
            tavily_api_key=os.environ.get("TAVILY_API_KEY") or None,
            keyless_search=os.environ.get("KEYLESS_SEARCH") != "off",
            wayback_url=None if wayback == "off" else wayback,
            rates_url=None if rates == "off" else rates,
            hermes_home=Path(os.environ.get("HERMES_HOME", ".hermes-home")),
            fetch_fixture_dir=Path(fixtures) if fixtures else None,
            web_dist=Path(dist) if Path(dist).is_dir() else None,
            secure_cookies=os.environ.get("SECURE_COOKIES") == "1",
            nli_url=os.environ.get("NLI_URL") or None,
            nli_api_key=os.environ.get("NLI_API_KEY") or None,
            visitor_hash_secret=os.environ.get("VISITOR_HASH_SECRET") or None,
            runs_per_visitor_per_day=int(limit)
            if (limit := os.environ.get("RUNS_PER_VISITOR_PER_DAY"))
            else None,
            max_competitor_workers=max(1, int(os.environ.get("MAX_COMPETITOR_WORKERS") or 3)),
            preflight_candidates=os.environ.get("PREFLIGHT_CANDIDATES") != "off",
            llm_pace=pace,
        )
