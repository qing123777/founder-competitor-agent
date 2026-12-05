"""The hosted demo limits how many runs one visitor starts a day, so free quotas last (#16)."""

from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.db import Database
from pricing_agent.settings import Settings
from pricing_agent.visitor_limit import VisitorLimit

START = {"product_description": "An AI support agent for small shops."}


def test_a_visitor_past_the_daily_limit_is_refused_with_a_reason_the_page_can_show(
    settings: Settings,
) -> None:
    with TestClient(create_app(replace(settings, runs_per_visitor_per_day=2))) as client:
        assert client.post("/api/runs", json=START).status_code == 201
        assert client.post("/api/runs", json=START).status_code == 201
        refused = client.post("/api/runs", json=START)

    assert refused.status_code == 429
    assert "2 runs per visitor a day" in refused.json()["detail"]


def test_clearing_cookies_does_not_reset_the_count(settings: Settings) -> None:
    with TestClient(create_app(replace(settings, runs_per_visitor_per_day=1))) as client:
        assert client.post("/api/runs", json=START).status_code == 201
        client.cookies.clear()  # a new session, from the same address
        assert client.post("/api/runs", json=START).status_code == 429


def test_another_visitor_has_their_own_count(database_url: str) -> None:
    db = Database(database_url)
    db.init_schema()
    limit = VisitorLimit(db, runs_per_day=1)
    limit.init_schema()

    assert limit.take("session-a", "203.0.113.1") is None
    assert limit.take("session-a", "203.0.113.1") is not None
    assert limit.take("session-b", "203.0.113.2") is None


def test_with_no_limit_set_every_start_is_allowed(database_url: str) -> None:
    limit = VisitorLimit(Database(database_url), runs_per_day=None)
    assert all(limit.take("session-a", "203.0.113.1") is None for _ in range(5))
