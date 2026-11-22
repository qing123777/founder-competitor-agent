"""Run: the entry point and main test seam. A founder's request in, labelled claims out."""

from __future__ import annotations

import logging
import threading
import uuid
from typing import Any
from urllib.parse import urlparse

from pricing_agent.agent import extract_claims
from pricing_agent.db import Database
from pricing_agent.pages import html_to_markdown, quote_on_page
from pricing_agent.provider_records import list_switches, record_switches
from pricing_agent.providers import Fetcher, FetchError, LLMConfig

log = logging.getLogger(__name__)

QUOTE_MISSING = "Quote not found on the saved page"
NO_LLM = "No language model could read the page: every provider failed"
OFFICIAL_PAGE = "Official pricing page"
INTERRUPTED = "The server restarted before the run finished"


def _company_from_url(url: str) -> str:
    host = urlparse(url).hostname or url
    return host.removeprefix("www.")


class RunService:
    def __init__(
        self,
        db: Database,
        fetcher: Fetcher,
        llm: LLMConfig,
        hermes_home: str,
        llm_fallbacks: tuple[LLMConfig, ...] = (),
    ) -> None:
        self.db = db
        self.fetcher = fetcher
        self.llm = llm
        self.hermes_home = hermes_home
        self.llm_fallbacks = llm_fallbacks

    def fail_interrupted_runs(self) -> None:
        """Run threads do not survive a restart, so a run still marked running at startup was cut off."""
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE runs SET status = 'failed', error = %s, finished_at = now() WHERE status = 'running'",
                (INTERRUPTED,),
            )

    def start(self, *, session_id: str, product_description: str, competitor_url: str) -> str:
        run_id = str(uuid.uuid4())
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO runs (id, session_id, product_description, status) "
                "VALUES (%s, %s, %s, 'running')",
                (run_id, session_id, product_description),
            )
        threading.Thread(target=self._execute, args=(run_id, competitor_url), daemon=True).start()
        return run_id

    def _execute(self, run_id: str, url: str) -> None:
        try:
            self._search_and_check(run_id, url)
            status, error = "done", None
        except Exception as exc:  # the run must always end, with the reason recorded
            log.exception("run %s failed", run_id)
            status, error = "failed", f"{type(exc).__name__}: {exc}"
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE runs SET status = %s, error = %s, finished_at = now() WHERE id = %s",
                (status, error, run_id),
            )

    def _search_and_check(self, run_id: str, url: str) -> None:
        try:
            page = self.fetcher.fetch(url)
        except FetchError as exc:
            record_switches(self.db, run_id, exc.switches)
            with self.db.connect() as conn:
                source_id = self._add_source(conn, run_id, url, exc.access_state)
                self._unknown_price(conn, run_id, source_id, url, exc.reason)
            return
        record_switches(self.db, run_id, page.switches)

        text = html_to_markdown(page.html)
        with self.db.connect() as conn:
            source_id = self._add_source(conn, run_id, url, "readable")
            conn.execute(
                "INSERT INTO saved_pages (source_id, url, text, raw_html) VALUES (%s, %s, %s, %s)",
                (source_id, url, text, page.html),
            )

        recorded = 0

        def store(fields: dict[str, Any]) -> None:
            nonlocal recorded
            label, reason = self._label(fields, text)
            with self.db.connect() as conn:
                self._add_claim(conn, run_id, source_id, fields, label, reason)
            recorded += 1

        failure = extract_claims(
            run_id=run_id,
            page_url=url,
            page_text=text,
            llm=self.llm,
            hermes_home=self.hermes_home,
            on_claim=store,
            fallbacks=self.llm_fallbacks,
            on_switch=lambda switch: record_switches(self.db, run_id, (switch,)),
        )
        if failure and not recorded:
            with self.db.connect() as conn:
                self._unknown_price(conn, run_id, source_id, url, NO_LLM)

    def _unknown_price(self, conn: Any, run_id: str, source_id: int, url: str, reason: str) -> None:
        claim = {"company": _company_from_url(url), "kind": "price", "value_text": "Unknown"}
        self._add_claim(conn, run_id, source_id, claim, "unknown", reason)

    @staticmethod
    def _label(fields: dict[str, Any], page_text: str) -> tuple[str, str]:
        if not quote_on_page(str(fields.get("quote", "")), page_text):
            return "unknown", QUOTE_MISSING
        return "verified", OFFICIAL_PAGE

    @staticmethod
    def _add_source(conn: Any, run_id: str, url: str, access_state: str) -> int:
        row = conn.execute(
            "INSERT INTO sources (run_id, url, source_type, access_state) VALUES (%s, %s, 'official', %s) "
            "RETURNING id",
            (run_id, url, access_state),
        ).fetchone()
        return row["id"]

    @staticmethod
    def _add_claim(
        conn: Any, run_id: str, source_id: int, claim: dict[str, Any], label: str, reason: str
    ) -> None:
        conn.execute(
            """INSERT INTO claims (run_id, company, plan, kind, value_text, amount, currency, unit, billing,
                                   quote, source_id, label, reason)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                run_id,
                claim.get("company", ""),
                claim.get("plan", ""),
                claim.get("kind", "price"),
                claim.get("value_text", ""),
                claim.get("amount"),
                claim.get("currency"),
                claim.get("unit"),
                claim.get("billing"),
                claim.get("quote", ""),
                source_id,
                label,
                reason,
            ),
        )

    def get(self, *, session_id: str, run_id: str) -> dict[str, Any] | None:
        try:
            uuid.UUID(run_id)
        except ValueError:
            return None
        with self.db.connect() as conn:
            run = conn.execute(
                "SELECT id, status, product_description, error FROM runs WHERE id = %s AND session_id = %s",
                (run_id, session_id),
            ).fetchone()
            if run is None:
                return None
            claims = conn.execute(
                """SELECT c.id, c.company, c.plan, c.kind, c.value_text, c.label, c.reason,
                          s.url AS source_url, s.access_state
                   FROM claims c JOIN sources s ON s.id = c.source_id
                   WHERE c.run_id = %s ORDER BY c.id""",
                (run_id,),
            ).fetchall()
        return {
            "id": str(run["id"]),
            "status": run["status"],
            "product_description": run["product_description"],
            "error": run["error"],
            "claims": [{**c, "id": f"c{c['id']}", "citation": i} for i, c in enumerate(claims, start=1)],
            "provider_switches": list_switches(self.db, run_id),
        }
