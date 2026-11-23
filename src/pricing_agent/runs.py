"""Run: the entry point and main test seam. A founder's request in, labelled claims out."""

from __future__ import annotations

import logging
import threading
import uuid
from typing import Any
from urllib.parse import urlparse

from pricing_agent.agent import find_and_check_claims
from pricing_agent.db import Database
from pricing_agent.evaluator import support_check
from pricing_agent.limits import RunBudget, RunLimits
from pricing_agent.pages import html_to_markdown
from pricing_agent.provider_records import list_switches, record_switches
from pricing_agent.providers import NLI, Fetcher, FetchError, LLMConfig, NLIError

log = logging.getLogger(__name__)

NO_LLM = "No language model could read the page: every provider failed"
INTERRUPTED = "The server restarted before the run finished"
NOT_CHECKED = "The evaluator agent did not check the claim"
NLI_FAILED = "The support check could not run"


def _company_from_url(url: str) -> str:
    host = urlparse(url).hostname or url
    return host.removeprefix("www.")


class RunService:
    def __init__(
        self,
        db: Database,
        fetcher: Fetcher,
        llm: LLMConfig,
        nli: NLI,
        hermes_home: str,
        limits: RunLimits,
        llm_fallbacks: tuple[LLMConfig, ...] = (),
    ) -> None:
        self.db = db
        self.limits = limits
        self.fetcher = fetcher
        self.llm = llm
        self.nli = nli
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
        budget = RunBudget(self.limits)
        try:
            self._search_and_check(run_id, url, budget)
            status, error = "done", None
        except Exception as exc:  # the run must always end, with the reason recorded
            log.exception("run %s failed", run_id)
            status, error = "failed", f"{type(exc).__name__}: {exc}"
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE runs SET status = %s, error = %s, finished_at = now(), run_seconds = %s, "
                "tool_calls = %s, limit_reached = %s WHERE id = %s",
                (
                    status,
                    error,
                    round(budget.elapsed(), 3),
                    budget.tool_calls,
                    budget.stopped_reason,
                    run_id,
                ),
            )

    def _search_and_check(self, run_id: str, url: str, budget: RunBudget) -> None:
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

        claims: dict[int, dict[str, Any]] = {}
        closed: list[str] = []  # set once the run has wrapped up; a late claim then starts out unknown
        claims_lock = threading.Lock()

        def record(fields: dict[str, Any]) -> int:
            with claims_lock, self.db.connect() as conn:
                late = closed[0] if closed else None
                claim_id = self._add_claim(conn, run_id, source_id, fields, "unknown" if late else None, late)
                budget.use_round(claim_id)  # reading this page was the claim's first search round
                claims[claim_id] = fields
            return claim_id

        def check(claim_id: int) -> dict[str, Any]:
            try:
                result, label, reason = support_check(claims[claim_id], text, self.nli)
            except NLIError as exc:
                log.warning("support check for claim %s failed: %s", claim_id, exc)
                result, label, reason = None, "unknown", NLI_FAILED
            support = result.as_dict() if result else {}
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE claims SET label = %s, reason = %s, quote_found = %s, numbers_match = %s, "
                    "nli_score = %s WHERE id = %s AND label IS NULL",
                    (
                        label,
                        reason,
                        support.get("quote_found"),
                        support.get("numbers_match"),
                        support.get("nli_score"),
                        claim_id,
                    ),
                )
            return {"label": label, "reason": reason, **support}

        failure = find_and_check_claims(
            run_id=run_id,
            page_url=url,
            page_text=text,
            llm=self.llm,
            hermes_home=self.hermes_home,
            record=record,
            check=check,
            fallbacks=self.llm_fallbacks,
            on_switch=lambda switch: record_switches(self.db, run_id, (switch,)),
            budget=budget,
        )
        stopped = budget.stopped_reason
        with claims_lock, self.db.connect() as conn:
            closed.append(stopped or NOT_CHECKED)
            # Every claim still without a label, including one whose check was cut off mid-way. A check that
            # lands later changes nothing: it only writes to claims with no label.
            conn.execute(
                "UPDATE claims SET label = 'unknown', reason = %s WHERE run_id = %s AND label IS NULL",
                (closed[0], run_id),
            )
            with conn.cursor() as cur:
                cur.executemany(
                    "UPDATE claims SET rounds_used = %s WHERE id = %s",
                    [(budget.rounds_used(claim_id), claim_id) for claim_id in claims],
                )
            # No claim came back: the price is still unknown, because the run stopped or every LLM failed.
            if not claims and (stopped or failure):
                self._unknown_price(conn, run_id, source_id, url, stopped or NO_LLM)

    def _unknown_price(self, conn: Any, run_id: str, source_id: int, url: str, reason: str) -> None:
        claim = {"company": _company_from_url(url), "kind": "price", "value_text": "Unknown"}
        self._add_claim(conn, run_id, source_id, claim, "unknown", reason)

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
        conn: Any, run_id: str, source_id: int, claim: dict[str, Any], label: str | None, reason: str | None
    ) -> int:
        row = conn.execute(
            """INSERT INTO claims (run_id, company, plan, kind, value_text, amount, currency, unit, billing,
                                   quote, source_id, label, reason)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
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
        ).fetchone()
        return row["id"]

    def get(self, *, session_id: str, run_id: str) -> dict[str, Any] | None:
        try:
            uuid.UUID(run_id)
        except ValueError:
            return None
        with self.db.connect() as conn:
            run = conn.execute(
                "SELECT id, status, product_description, error, run_seconds, tool_calls, "
                "direction_questions, limit_reached FROM runs WHERE id = %s AND session_id = %s",
                (run_id, session_id),
            ).fetchone()
            if run is None:
                return None
            claims = conn.execute(
                """SELECT c.id, c.company, c.plan, c.kind, c.value_text, c.quote, c.label, c.reason,
                          c.quote_found, c.numbers_match, c.nli_score, c.rounds_used, s.url AS source_url,
                          s.id AS source_id, s.source_type, s.access_state, s.read_at,
                          EXISTS (SELECT 1 FROM saved_pages p WHERE p.source_id = s.id) AS has_saved_page
                   FROM claims c JOIN sources s ON s.id = c.source_id
                   WHERE c.run_id = %s ORDER BY c.id""",
                (run_id,),
            ).fetchall()
        return {
            "id": str(run["id"]),
            "status": run["status"],
            "product_description": run["product_description"],
            "error": run["error"],
            # What the run used of its limits; empty while it runs.
            "records": {
                "run_seconds": run["run_seconds"],
                "tool_calls": run["tool_calls"],
                "direction_questions": run["direction_questions"],  # 0 until direction questions exist (#12)
                "limit_reached": run["limit_reached"],
            },
            "claims": [_claim_out(c, i) for i, c in enumerate(claims, start=1)],
            "provider_switches": list_switches(self.db, run_id),
        }


# Row columns that go into `support_check` or `source` rather than the claim's top level.
_NESTED = {
    *("quote_found", "numbers_match", "nli_score"),
    *("source_id", "source_url", "source_type", "access_state", "read_at", "has_saved_page"),
}


def _claim_out(row: dict[str, Any], citation: int) -> dict[str, Any]:
    """One claim for the API. `support_check` is what the evaluator agent did; empty until it has run.
    `source` is the cited page, for the citation side panel."""
    fields = {k: v for k, v in row.items() if k not in _NESTED}
    support = None
    if row["quote_found"] is not None:
        support = {
            "quote_found": row["quote_found"],
            "numbers_match": row["numbers_match"],
            "nli_score": None if row["nli_score"] is None else round(float(row["nli_score"]), 4),
        }
    source = {
        "id": row["source_id"],
        "url": row["source_url"],
        "source_type": row["source_type"],
        "access_state": row["access_state"],
        "read_at": row["read_at"].isoformat(),
        "has_saved_page": row["has_saved_page"],
    }
    return {**fields, "id": f"c{row['id']}", "citation": citation, "support_check": support, "source": source}
