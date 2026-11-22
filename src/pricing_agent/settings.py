"""App settings, read from the environment in production and built directly in tests."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from pricing_agent.limits import RunLimits


@dataclass(frozen=True)
class Settings:
    database_url: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    hermes_home: Path
    # Fetch provider: a folder of saved pages (index.json maps URL -> file). Real fetching comes later.
    fetch_fixture_dir: Path | None = None
    web_dist: Path | None = None
    secure_cookies: bool = False
    # NLI provider: an HTTP endpoint in the Hugging Face text-classification format.
    # Unset: the support check cannot run, so no claim is verified.
    nli_url: str | None = None
    nli_api_key: str | None = None
    # Fixed in code (10 minutes, 100 tool calls, 3 search rounds per claim); tests pass smaller ones.
    run_limits: RunLimits = RunLimits()

    @classmethod
    def from_env(cls) -> Settings:
        def need(name: str) -> str:
            value = os.environ.get(name)
            if not value:
                raise RuntimeError(f"Set the {name} environment variable.")
            return value

        fixtures = os.environ.get("FETCH_FIXTURE_DIR")
        dist = os.environ.get("WEB_DIST", "web/dist")
        return cls(
            database_url=need("DATABASE_URL"),
            llm_base_url=need("LLM_BASE_URL"),
            llm_api_key=need("LLM_API_KEY"),
            llm_model=need("LLM_MODEL"),
            hermes_home=Path(os.environ.get("HERMES_HOME", ".hermes-home")),
            fetch_fixture_dir=Path(fixtures) if fixtures else None,
            web_dist=Path(dist) if Path(dist).is_dir() else None,
            secure_cookies=os.environ.get("SECURE_COOKIES") == "1",
            nli_url=os.environ.get("NLI_URL") or None,
            nli_api_key=os.environ.get("NLI_API_KEY") or None,
        )
