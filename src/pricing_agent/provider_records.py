"""Run records: each provider switch a run made, stored in Postgres and returned with the run."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pricing_agent.db import Database
from pricing_agent.fallback import ProviderSwitch


def record_switches(db: Database, run_id: str, switches: Iterable[ProviderSwitch]) -> None:
    rows = [(run_id, s.kind, s.from_provider, s.to_provider, s.reason) for s in switches]
    if not rows:
        return
    with db.connect() as conn, conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO provider_switches (run_id, kind, from_provider, to_provider, reason) "
            "VALUES (%s, %s, %s, %s, %s)",
            rows,
        )


def list_switches(db: Database, run_id: str) -> list[dict[str, Any]]:
    with db.connect() as conn:
        return conn.execute(
            "SELECT kind, from_provider, to_provider, reason FROM provider_switches "
            "WHERE run_id = %s ORDER BY id",
            (run_id,),
        ).fetchall()
