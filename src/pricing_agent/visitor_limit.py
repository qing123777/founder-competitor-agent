"""How many runs one visitor may start a day on the hosted demo, so the free quotas last for every judge
(#16). Off unless RUNS_PER_VISITOR_PER_DAY is set, so local runs and tests have no limit.

A visitor is their session cookie or their IP address: clearing cookies does not reset the count. The IP is
stored only as a hash. Counts live in Postgres, since a free host restarts and forgets its memory."""

from __future__ import annotations

import hashlib

from pricing_agent.db import Database

SCHEMA = """
CREATE TABLE IF NOT EXISTS run_starts (
    session_id TEXT NOT NULL,
    ip_hash TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS run_starts_session ON run_starts (session_id, started_at);
CREATE INDEX IF NOT EXISTS run_starts_ip ON run_starts (ip_hash, started_at);
"""


class VisitorLimit:
    def __init__(self, db: Database, runs_per_day: int | None) -> None:
        self.db = db
        self.runs_per_day = runs_per_day

    def init_schema(self) -> None:
        with self.db.connect() as conn:
            conn.execute(SCHEMA)

    def take(self, session_id: str, ip: str) -> str | None:
        """Count one run start for this visitor and return None, or, when the visitor already started the
        day's allowance in the last 24 hours, return what the founder reads instead. Two starts at once
        cannot both pass the limit."""
        if self.runs_per_day is None:
            return None
        ip_hash = hashlib.sha256(ip.encode()).hexdigest()
        with self.db.connect() as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('run_starts'))")
            row = conn.execute(
                "SELECT count(*) AS n FROM run_starts WHERE (session_id = %s OR ip_hash = %s)"
                " AND started_at > now() - interval '24 hours'",
                (session_id, ip_hash),
            ).fetchone()
            if row is not None and row["n"] >= self.runs_per_day:
                runs = "run" if self.runs_per_day == 1 else "runs"
                return (
                    f"This demo allows {self.runs_per_day} {runs} per visitor a day, so its free model "
                    "quotas last for everyone. Please try again tomorrow, or run it on your own computer "
                    "(see the README)."
                )
            conn.execute(
                "INSERT INTO run_starts (session_id, ip_hash) VALUES (%s, %s)", (session_id, ip_hash)
            )
        return None
