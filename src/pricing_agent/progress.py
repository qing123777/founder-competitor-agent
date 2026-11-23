"""Live progress (ticket #13): what the two agents do with each claim, in plain words, for the founder.

Each step is written to Postgres in the same transaction as the claim change it describes, so a page reload
reads the same progress back (ADR 0005). The app streams the rows to the browser over SSE. No raw logs: a
caption is one short sentence a founder understands.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from typing import Any, Literal

from sse_starlette import ServerSentEvent
from starlette.concurrency import run_in_threadpool

from pricing_agent import includes
from pricing_agent.db import Database
from pricing_agent.labels import OFFICIAL_PAGE

Step = Literal["found", "handed", "checking", "sentback", "labelled"]

# Which agent holds the claim after each step; a labelled claim is done.
AGENT_OF: dict[str, str | None] = {
    "found": "main",
    "handed": "evaluator",
    "checking": "evaluator",
    "sentback": "main",
    "labelled": None,
}

HANDED = "Handed to the evaluator agent"
CHECKING = "Checking the quote on the saved page…"

# Proxies buffer or drop a silent stream, so the stream sends a comment at least this often.
KEEPALIVE_SECONDS = 15


def add(conn: Any, run_id: str, claim_id: int, step: Step, caption: str, label: str | None = None) -> None:
    # Both agents write events at once. An id is given at insert but seen at commit, so without this lock a
    # later id could commit first and the stream, which reads past the last id it sent, would skip the earlier
    # one. The lock lasts until the transaction commits, so a run's events commit in id order.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 13))", (run_id,))
    conn.execute(
        "INSERT INTO progress_events (run_id, claim_id, step, caption, label) VALUES (%s, %s, %s, %s, %s)",
        (run_id, claim_id, step, caption, label),
    )


def found(conn: Any, run_id: str, claim_id: int, claim: dict[str, Any]) -> None:
    """The main agent recorded a claim."""
    value = str(claim.get("value_text", ""))
    kind = claim.get("kind")
    if kind == "price":
        caption = f"Found a price: {value}"
    elif kind == "included":
        plan = claim.get("plan") or "a plan"
        match claim.get("inclusion"):
            case includes.FREE_QUOTA:
                caption = f"Found the free quota of {plan}: {value}"
            case includes.FEATURE:
                caption = f"Found a key feature of {plan}: {value}"
            case _:
                caption = f"Found what {plan} includes: {value}"
    else:
        caption = f"Found a fact: {value}"
    add(conn, run_id, claim_id, "found", caption)


def handed(conn: Any, run_id: str, claim_id: int) -> None:
    add(conn, run_id, claim_id, "handed", HANDED)


def checking(conn: Any, run_id: str, claim_id: int) -> None:
    add(conn, run_id, claim_id, "checking", CHECKING)


def sent_back(conn: Any, run_id: str, claim_id: int, reason: str) -> None:
    """The evaluator agent returns a claim to the main agent, saying why (the rules come with ticket #6)."""
    add(conn, run_id, claim_id, "sentback", f"Sent back: {reason}")


def labelled(conn: Any, run_id: str, claim_id: int, label: str, reason: str | None) -> None:
    name = label[0].upper() + label[1:]
    caption = name if not reason or reason == OFFICIAL_PAGE else f"{name}: {reason}"
    add(conn, run_id, claim_id, "labelled", caption, label)


def run_status(db: Database, *, session_id: str, run_id: str) -> str | None:
    """The run's status, or None when it is not this visitor's run."""
    try:
        uuid.UUID(run_id)
    except ValueError:
        return None
    with db.connect() as conn:
        row = conn.execute(
            "SELECT status FROM runs WHERE id = %s AND session_id = %s", (run_id, session_id)
        ).fetchone()
    return row["status"] if row else None


def events_after(db: Database, run_id: str, after: int) -> list[dict[str, Any]]:
    """The run's progress events after event `after` (0: all), oldest first, as sent to the browser."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, claim_id, step, caption, label, at FROM progress_events "
            "WHERE run_id = %s AND id > %s ORDER BY id",
            (run_id, after),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "claim_id": f"c{r['claim_id']}",
            "step": r["step"],
            "agent": AGENT_OF[r["step"]],
            "caption": r["caption"],
            "label": r["label"],
            "at": r["at"].isoformat(),
        }
        for r in rows
    ]


POLL_SECONDS = 0.3
LIVE = frozenset({"proposing", "running"})  # run statuses whose stream stays open


async def stream(db: Database, session_id: str, run_id: str, after: int) -> AsyncIterator[ServerSentEvent]:
    """The run's progress after event `after`, then new events as they are written, until the run ends; then
    one `end` event with the run's status. Each event's id lets a reconnecting EventSource resume."""
    while True:
        # Status first: events written before the run ended are then all read below.
        status = await run_in_threadpool(lambda: run_status(db, session_id=session_id, run_id=run_id))
        for event in await run_in_threadpool(events_after, db, run_id, after):
            after = event["id"]
            yield ServerSentEvent(json.dumps(event, ensure_ascii=False), event="progress", id=str(after))
        # A run still proposing competitors keeps the stream open; one waiting for the founder ends it, and
        # the page opens a new stream once the founder confirms (ticket #11).
        if status not in LIVE:
            yield ServerSentEvent(json.dumps({"status": status}), event="end")
            return
        await asyncio.sleep(POLL_SECONDS)
