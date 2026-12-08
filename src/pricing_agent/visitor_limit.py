"""How much one visitor may ask of the hosted demo, so the free model quotas last for every judge (#16).
Off unless RUNS_PER_VISITOR_PER_DAY is set, so local runs and tests have no limit.

- Runs: each visitor (session cookie) may start that many runs in 24 hours. One address may start three times
  as many, so judges behind one venue's network do not share one count, while clearing cookies over and over
  still stops somewhere.
- Follow-ups: each run takes at most `FOLLOWUPS_PER_RUN` questions, since each one calls the model.

Counts live in Postgres, since a free host restarts and forgets its memory. An address is stored only as an
HMAC with a server secret, never in a form that can be turned back into the address, and rows older than
24 hours are deleted."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

from pricing_agent.db import Database

IP_FACTOR = 3  # one address may start this many times the per-visitor allowance
FOLLOWUPS_PER_RUN = 10

SCHEMA = """
CREATE TABLE IF NOT EXISTS run_starts (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    ip_hash TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS run_starts_session ON run_starts (session_id, started_at);
CREATE INDEX IF NOT EXISTS run_starts_ip ON run_starts (ip_hash, started_at);
"""

TRY_TOMORROW = "so its free model quotas last for everyone. Please try again tomorrow."


@dataclass(frozen=True)
class Taken:
    """The outcome of `VisitorLimit.take`: the refusal to show, or the counted start (None when no limit)."""

    refusal: str | None = None
    start_id: int | None = None


class VisitorLimit:
    def __init__(self, db: Database, runs_per_day: int | None, secret: bytes) -> None:
        self.db = db
        self.runs_per_day = runs_per_day
        self.secret = secret

    def init_schema(self) -> None:
        with self.db.connect() as conn:
            conn.execute(SCHEMA)

    def take(self, session_id: str, ip: str | None) -> Taken:
        """Count one run start for this visitor, or refuse it. Two starts at once cannot both pass the limit.
        With no address known, only the per-visitor count applies. Hand the result to `refund` if the run
        then fails to start."""
        if self.runs_per_day is None:
            return Taken()
        ip_hash = hmac.new(self.secret, ip.encode(), hashlib.sha256).hexdigest() if ip else None
        with self.db.connect() as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('run_starts'))")
            conn.execute("DELETE FROM run_starts WHERE started_at <= now() - interval '24 hours'")
            mine = conn.execute(
                "SELECT count(*) AS n FROM run_starts WHERE session_id = %s", (session_id,)
            ).fetchone()
            if mine is not None and mine["n"] >= self.runs_per_day:
                runs = "run" if self.runs_per_day == 1 else "runs"
                return Taken(
                    refusal=f"This demo allows {self.runs_per_day} {runs} per visitor a day, {TRY_TOMORROW}"
                )
            if ip_hash is not None:
                here = conn.execute(
                    "SELECT count(*) AS n FROM run_starts WHERE ip_hash = %s", (ip_hash,)
                ).fetchone()
                if here is not None and here["n"] >= self.runs_per_day * IP_FACTOR:
                    return Taken(
                        refusal=f"This demo's daily runs from your network are used up, {TRY_TOMORROW}"
                    )
            row = conn.execute(
                "INSERT INTO run_starts (session_id, ip_hash) VALUES (%s, %s) RETURNING id",
                (session_id, ip_hash),
            ).fetchone()
        return Taken(start_id=row["id"] if row else None)

    def refund(self, taken: Taken) -> None:
        """Give back a counted start whose run did not start."""
        if taken.start_id is not None:
            with self.db.connect() as conn:
                conn.execute("DELETE FROM run_starts WHERE id = %s", (taken.start_id,))

    def followup_refusal(self, run_id: str) -> str | None:
        """The refusal to show when this run has had its follow-ups, or None."""
        if self.runs_per_day is None:
            return None
        with self.db.connect() as conn:
            row = conn.execute("SELECT count(*) AS n FROM followups WHERE run_id = %s", (run_id,)).fetchone()
        if row is not None and row["n"] >= FOLLOWUPS_PER_RUN:
            # A day's wait gives this run no more questions; a new run (if the visitor has one left) does.
            return (
                f"This demo allows {FOLLOWUPS_PER_RUN} follow-up questions per run, so its free model quotas "
                "last for everyone. Start a new run to ask more."
            )
        return None
