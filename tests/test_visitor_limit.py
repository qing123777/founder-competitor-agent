"""The hosted demo limits what one visitor asks of it, so free quotas last (#16): runs per visitor a day, a
looser cap per address, and follow-ups per run."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import SESSION_COOKIE, create_app
from pricing_agent.db import Database
from pricing_agent.runs import RunService
from pricing_agent.settings import Settings
from pricing_agent.visitor_limit import FOLLOWUPS_PER_RUN, IP_FACTOR, VisitorLimit

START = {"product_description": "An AI support agent for small shops."}
SECRET = b"test-secret-not-real"


def _limit(database_url: str, runs_per_day: int | None = 1) -> VisitorLimit:
    db = Database(database_url)
    limit = VisitorLimit(db, runs_per_day, SECRET)
    limit.init_schema()
    return limit


def test_a_visitor_past_the_daily_limit_is_refused_with_a_reason_the_page_can_show(
    settings: Settings,
) -> None:
    with TestClient(create_app(replace(settings, runs_per_visitor_per_day=2))) as client:
        assert client.post("/api/runs", json=START).status_code == 201
        assert client.post("/api/runs", json=START).status_code == 201
        refused = client.post("/api/runs", json=START)

    assert refused.status_code == 429
    assert "2 runs per visitor a day" in refused.json()["detail"]
    assert "README" not in refused.json()["detail"]


def test_visitors_behind_one_address_each_have_their_own_count_up_to_the_address_cap(
    settings: Settings,
) -> None:
    """Judges at one venue share an address; clearing cookies again and again still stops at the cap."""
    with TestClient(create_app(replace(settings, runs_per_visitor_per_day=1))) as client:
        for _ in range(IP_FACTOR):
            client.cookies.clear()  # a new visitor, from the same address
            assert client.post("/api/runs", json=START).status_code == 201
        client.cookies.clear()
        refused = client.post("/api/runs", json=START)

    assert refused.status_code == 429
    assert "from your network" in refused.json()["detail"]


def test_with_no_address_known_only_the_visitor_count_applies(database_url: str) -> None:
    limit = _limit(database_url)
    for n in range(IP_FACTOR + 1):
        assert limit.take(f"session-{n}", None).refusal is None
    assert limit.take("session-0", None).refusal is not None


def test_an_address_is_stored_only_as_a_keyed_hash(database_url: str) -> None:
    limit = _limit(database_url)
    limit.take("session-a", "203.0.113.7")
    with limit.db.connect() as conn:
        row = conn.execute("SELECT ip_hash FROM run_starts WHERE session_id = 'session-a'").fetchone()
    assert row is not None
    assert row["ip_hash"] != hashlib.sha256(b"203.0.113.7").hexdigest()  # a plain hash can be reversed
    assert "203.0.113.7" not in row["ip_hash"]


def test_counts_older_than_a_day_are_deleted(database_url: str) -> None:
    limit = _limit(database_url)
    with limit.db.connect() as conn:
        conn.execute(
            "INSERT INTO run_starts (session_id, ip_hash, started_at)"
            " VALUES ('old', NULL, now() - interval '25 hours')"
        )
    assert limit.take("old", None).refusal is None  # yesterday's start does not count
    with limit.db.connect() as conn:
        row = conn.execute("SELECT count(*) AS n FROM run_starts WHERE session_id = 'old'").fetchone()
    assert row is not None and row["n"] == 1


def test_a_run_that_fails_to_start_does_not_use_up_the_visitor_s_allowance(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: object, **kwargs: object) -> str:
        raise RuntimeError("database went away")

    with TestClient(
        create_app(replace(settings, runs_per_visitor_per_day=1)), raise_server_exceptions=False
    ) as client:
        with monkeypatch.context() as patch:
            patch.setattr(RunService, "start", broken)
            assert client.post("/api/runs", json=START).status_code == 500
        assert client.post("/api/runs", json=START).status_code == 201


def test_with_no_limit_set_every_start_is_allowed(database_url: str) -> None:
    limit = _limit(database_url, runs_per_day=None)
    assert all(limit.take("session-a", "203.0.113.1").refusal is None for _ in range(5))


def test_a_run_past_its_follow_up_limit_is_refused_with_a_reason(settings: Settings) -> None:
    sid, run_id = "visitor-with-many-questions", str(uuid.uuid4())
    with TestClient(create_app(replace(settings, runs_per_visitor_per_day=3))) as client:
        db = Database(settings.database_url)
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO runs (id, session_id, product_description, status) VALUES (%s, %s, 'x', 'done')",
                (run_id, sid),
            )
            for n in range(FOLLOWUPS_PER_RUN):
                conn.execute(
                    "INSERT INTO followups (run_id, question, kind, answer) VALUES (%s, %s, 'answer', 'a')",
                    (run_id, f"question {n}"),
                )
        client.cookies.set(SESSION_COOKIE, sid)
        refused = client.post(f"/api/runs/{run_id}/followups", json={"message": "One more?"})
        client.cookies.set(SESSION_COOKIE, "someone-else")
        not_theirs = client.post(f"/api/runs/{run_id}/followups", json={"message": "One more?"})

    assert refused.status_code == 429
    assert f"{FOLLOWUPS_PER_RUN} follow-up questions per run" in refused.json()["detail"]
    assert not_theirs.status_code == 404  # another visitor's run is not found, never "limited"
