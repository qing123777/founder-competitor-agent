"""Citations: the saved page behind a claim, for the citation side panel."""

from __future__ import annotations

import uuid

from pricing_agent.db import Database


def saved_page_text(db: Database, *, session_id: str, run_id: str, source_id: int) -> str | None:
    """The cleaned text of a source's saved page, only for the visitor who owns the run. The raw HTML is
    never sent: it is untrusted, and the panel shows plain text."""
    try:
        uuid.UUID(run_id)
    except ValueError:
        return None
    with db.connect() as conn:
        row = conn.execute(
            """SELECT p.text FROM saved_pages p
               JOIN sources s ON s.id = p.source_id
               JOIN runs r ON r.id = s.run_id
               WHERE s.id = %s AND r.id = %s AND r.session_id = %s""",
            (source_id, run_id, session_id),
        ).fetchone()
    return None if row is None else row["text"]
