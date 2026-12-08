"""Usage per run (#43): what one run used, for the run page and the AI disclosure's usage estimate.

Counted per run: model requests and tokens per model (`llm_pace.py` reads them from each reply and names the
model the reply names, so a fallback model that answered is the one counted; a request that failed or was
refused counts with no tokens), tool calls per tool name (the agents' tools, code spawning an evaluator agent,
and steps the run's code takes itself), outside services (web searches, pages fetched, retries through
Scrapfly, Wayback copies, NLI checks, exchange-rate calls). The run's time is not kept here: the page counts
it from the run's `started_at` to its `finished_at`.

The run being counted rides in a context variable: a run's thread sets it (`counting`), and Hermes copies
context variables into every thread it starts (agent turns, parallel tool calls, evaluator agents, model
requests), so a count anywhere below lands on its run. Code that starts a thread of its own copies the
context (`agent._converse`). Counts go straight to Postgres as one upsert each, which adds up correctly under
parallel evaluator threads and lets the page show them while the run goes on. A count never fails the run.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, Protocol

from pricing_agent.db import Database

log = logging.getLogger(__name__)

# Counting went live with the deploy of 2026-12-06 about 16:20 UTC: an older run has only later follow-ups.
COUNTED_SINCE = datetime(2026, 12, 6, 16, 20, tzinfo=UTC)

MODEL = "model"
TOOL = "tool"
SERVICE = "service"

# Outside services, as stored and as the run API names them.
SEARCHES = "searches"  # web search calls (Tavily, keyless), one per provider asked
PAGES = "pages"  # pages fetched for the run (a plain fetch, or Scrapfly after a bot check)
SCRAPFLY = "scrapfly"  # fetches retried through Scrapfly
WAYBACK = "wayback"  # archived copies taken from the Wayback Machine
NLI = "nli"  # NLI support checks
RATES = "rates"  # exchange-rate calls to Frankfurter
SERVICES = (SEARCHES, PAGES, SCRAPFLY, WAYBACK, NLI, RATES)


class Meter(Protocol):
    """Where one run's counts go."""

    def add(
        self, kind: str, name: str, calls: int = 1, input_tokens: int = 0, output_tokens: int = 0
    ) -> None: ...


class RunUsage:
    """One run's counts, added to Postgres as they happen."""

    def __init__(self, db: Database, run_id: str) -> None:
        self.db = db
        self.run_id = run_id

    def add(
        self, kind: str, name: str, calls: int = 1, input_tokens: int = 0, output_tokens: int = 0
    ) -> None:
        try:
            with self.db.connect() as conn:
                conn.execute(
                    """INSERT INTO run_usage (run_id, kind, name, calls, input_tokens, output_tokens)
                       VALUES (%s, %s, %s, %s, %s, %s)
                       ON CONFLICT (run_id, kind, name) DO UPDATE SET
                           calls = run_usage.calls + EXCLUDED.calls,
                           input_tokens = run_usage.input_tokens + EXCLUDED.input_tokens,
                           output_tokens = run_usage.output_tokens + EXCLUDED.output_tokens""",
                    (self.run_id, kind, name[:200], calls, input_tokens, output_tokens),
                )
        except Exception:  # counting must never fail the run
            log.exception("could not count %s %s for run %s", kind, name, self.run_id)


_current: ContextVar[Meter | None] = ContextVar("pricing_agent_usage", default=None)


@contextmanager
def counting(meter: Meter) -> Iterator[None]:
    """Count everything done in this context, and in the threads Hermes starts from it, to `meter`."""
    token = _current.set(meter)
    try:
        yield
    finally:
        _current.reset(token)


def current() -> Meter | None:
    return _current.get()


def _add(kind: str, name: str, calls: int = 1, input_tokens: int = 0, output_tokens: int = 0) -> None:
    meter = _current.get()
    if meter is not None:
        meter.add(kind, name, calls, input_tokens, output_tokens)


def count_tool(name: str) -> None:
    _add(TOOL, name)


def count_service(name: str) -> None:
    _add(SERVICE, name)


def counted_tool(name: str, handler: Any) -> Any:
    """A Hermes tool handler that counts each call of tool `name` first."""

    def handle(*args: Any, **kwargs: Any) -> Any:
        count_tool(name)
        return handler(*args, **kwargs)

    return handle


def read(db: Database, run_id: str) -> dict[str, Any]:
    """The run's counts as the run API shows them: models and tools most used first, every service named, and
    whether the run started before counting did (`partial`)."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT kind, name, calls, input_tokens, output_tokens FROM run_usage WHERE run_id = %s "
            "ORDER BY calls DESC, name",
            (run_id,),
        ).fetchall()
        run = conn.execute("SELECT created_at FROM runs WHERE id = %s", (run_id,)).fetchone()
    models = [
        {
            "name": r["name"],
            "calls": r["calls"],
            "input_tokens": r["input_tokens"],
            "output_tokens": r["output_tokens"],
        }
        for r in rows
        if r["kind"] == MODEL
    ]
    tools = [{"name": r["name"], "calls": r["calls"]} for r in rows if r["kind"] == TOOL]
    services = dict.fromkeys(SERVICES, 0)
    services.update({r["name"]: r["calls"] for r in rows if r["kind"] == SERVICE})
    partial = run is not None and run["created_at"] < COUNTED_SINCE
    return {"models": models, "tools": tools, "services": services, "partial": partial}
