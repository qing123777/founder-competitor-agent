"""Settings never show a key: a logged or printed Settings must not leak one."""

from __future__ import annotations

from pathlib import Path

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
