"""Run history (#33), through the Run seam: a visitor lists the runs their browser made, newest first, and
never another visitor's."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import FakeLLM, Pages, pricing_page_and_model, start_run


def test_a_visitor_lists_their_own_runs_newest_first(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    app = create_app(settings)
    with TestClient(app) as owner, TestClient(app) as stranger:
        first = start_run(owner)
        second = start_run(owner)
        mine = owner.get("/api/runs").json()
        theirs = stranger.get("/api/runs").json()

    assert [r["id"] for r in mine["runs"]] == [second["id"], first["id"]]
    row = mine["runs"][0]
    assert row["product_description"] == "AI support agent for SaaS"
    assert row["status"] == second["status"]
    assert row["created_at"]  # an ISO time the page shows as a date
    assert theirs == {"runs": []}
