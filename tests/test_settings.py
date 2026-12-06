"""Settings never show a key: a logged or printed Settings must not leak one."""

from __future__ import annotations

from pathlib import Path

import pytest

from pricing_agent.settings import Settings


def test_the_settings_repr_holds_no_key() -> None:
    settings = Settings(
        database_url="postgresql://localhost/db",
        llm_base_url="https://llm.example/v1",
        llm_api_key="llm-key-not-real",
        llm_model="some-model",
        hermes_home=Path("hermes"),
        nli_api_key="nli-key-not-real",
        scrapfly_api_key="scrapfly-key-not-real",
    )

    shown = repr(settings)
    assert "some-model" in shown
    for key in ("llm-key-not-real", "nli-key-not-real", "scrapfly-key-not-real"):
        assert key not in shown


def test_the_run_limit_per_visitor_is_off_unless_the_environment_sets_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "llm-key-not-real")
    monkeypatch.setenv("LLM_MODEL", "some-model")
    monkeypatch.delenv("RUNS_PER_VISITOR_PER_DAY", raising=False)
    assert Settings.from_env().runs_per_visitor_per_day is None

    monkeypatch.setenv("RUNS_PER_VISITOR_PER_DAY", "3")
    assert Settings.from_env().runs_per_visitor_per_day == 3
