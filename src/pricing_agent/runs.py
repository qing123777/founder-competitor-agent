"""Run: the entry point and main test seam. A founder's request in, labelled claims out."""

from __future__ import annotations

import logging
import threading
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from pricing_agent import progress
from pricing_agent.agent import UnknownSource, find_and_check_claims
from pricing_agent.db import Database
from pricing_agent.evaluator import support_check
from pricing_agent.fetching import ROBOTS
from pricing_agent.labels import (
    CONTACT_SALES,
    IMAGE_ONLY,
    Evidence,
    archived_date,
    asks_to_contact_sales,
    host_of,
    is_contact_sales,
    label_claim,
    settle,
    source_type_for,
)
from pricing_agent.limits import RunBudget, RunLimits
from pricing_agent.pages import (
    amount_and_currency,
    html_to_markdown,
    page_date,
    price_only_in_image,
    shows_a_price,
)
from pricing_agent.provider_records import list_switches, record_switches
from pricing_agent.providers import NLI, Archive, Fetcher, FetchError, LLMConfig, NLIError, NoArchive

log = logging.getLogger(__name__)

NO_LLM = "No language model could read the page: every provider failed"
INTERRUPTED = "The server restarted before the run finished"
NOT_CHECKED = "The evaluator agent did not check the claim"
NLI_FAILED = "The support check could not run"
NOT_READ = "Read this page with read_page before recording a claim from it"
UNKNOWN_VALUE = "Unknown"


@dataclass(frozen=True)
class _Source:
    """A page the run tried to read. `text` is None when it could not be read (no saved page)."""

    id: int
    url: str
    source_type: str
    access_state: str
    page_date: date | None = None
    text: str | None = None
    image_only: bool = False
    reason: str | None = None  # why it could not be read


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
        archive: Archive | None = None,
    ) -> None:
        self.db = db
        self.limits = limits
        self.fetcher = fetcher
        self.llm = llm
        self.nli = nli
        self.hermes_home = hermes_home
        self.llm_fallbacks = llm_fallbacks
        self.archive = archive or NoArchive()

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

    # ---- pages ----

    def _save_page(self, run_id: str, url: str, source_type: str, html: str, day: date | None) -> _Source:
        """Save a page the run read. A page that sends visitors to sales and states no amount gets the
        access state "contact sales"; one whose prices seem to be only in an image is marked for the label
        rules, since images are never read."""
        text = html_to_markdown(html)
        state = "contact sales" if asks_to_contact_sales(text) and not shows_a_price(text) else "readable"
        with self.db.connect() as conn:
            source_id = self._add_source(conn, run_id, url, state, source_type, day)
            conn.execute(
                "INSERT INTO saved_pages (source_id, url, text, raw_html) VALUES (%s, %s, %s, %s)",
                (source_id, url, text, html),
            )
        return _Source(source_id, url, source_type, state, day, text, price_only_in_image(html, text))

    def _fetch_page(self, run_id: str, url: str, source_type: str) -> _Source:
        """Fetch and save one page; a page that cannot be read is stored with its access state."""
        try:
            page = self.fetcher.fetch(url)
        except FetchError as exc:
            record_switches(self.db, run_id, exc.switches)
            with self.db.connect() as conn:
                source_id = self._add_source(conn, run_id, url, exc.access_state, source_type, None)
            return _Source(source_id, url, source_type, exc.access_state, reason=exc.reason)
        record_switches(self.db, run_id, page.switches)
        day = archived_date(url) if source_type == "archived copy" else page_date(page.html)
        return self._save_page(run_id, url, source_type, page.html, day)

    def _first_page(self, run_id: str, url: str) -> tuple[_Source, _Source | None, str]:
        """The competitor's own page, or when it cannot be read (and the site does not ask agents to stay
        away), the newest archived copy of it. Returns the official source, the page the main agent reads
        (None when there is nothing to read) and how that page is introduced to it."""
        official = self._fetch_page(run_id, url, "official")
        if official.text is not None:
            return official, official, f"Saved page from {url}"
        copy = None if official.reason == ROBOTS else self.archive.latest(url)
        if copy is None:
            return official, None, ""
        archived = self._save_page(run_id, copy.url, "archived copy", copy.html, copy.captured)
        intro = (
            f"The page {url} could not be read ({official.reason}). Archived copy of it, taken "
            f"{copy.captured.isoformat()}, saved from {copy.url}"
        )
        return official, archived, intro

    # ---- the run ----

    def _search_and_check(self, run_id: str, url: str, budget: RunBudget) -> None:
        official, first, intro = self._first_page(run_id, url)
        if first is None or first.text is None:
            with self.db.connect() as conn:
                self._unknown_price(conn, run_id, official.id, host_of(url), official.reason or NO_LLM)
            return

        sources: dict[str, _Source] = {official.url: official, first.url: first}
        claims: dict[int, dict[str, Any]] = {}
        claim_source: dict[int, _Source] = {}
        supported: set[int] = set()
        closed: list[str] = []  # set once the run has wrapped up; a late claim then starts out unknown
        claims_lock = threading.Lock()

        def read(page_url: str) -> dict[str, Any]:
            with claims_lock:
                source = sources.get(page_url)
            if source is None:
                source = self._fetch_page(run_id, page_url, source_type_for(page_url, url))
                with claims_lock:
                    sources.setdefault(page_url, source)
            if source.text is None:
                return {"error": f"The page could not be read: {source.reason}", "url": page_url}
            return {"url": page_url, "source_type": source.source_type, "text": source.text}

        def record(fields: dict[str, Any]) -> int:
            source_url = str(fields.pop("source_url", None) or first.url)
            with claims_lock:
                source = sources.get(source_url)
            if source is None or source.text is None:
                raise UnknownSource(NOT_READ)
            fields = _as_shown(fields)
            with claims_lock, self.db.connect() as conn:
                late = closed[0] if closed else None
                claim_id = self._add_claim(conn, run_id, source.id, fields, "unknown" if late else None, late)
                progress.found(conn, run_id, claim_id, fields)
                if late:
                    progress.labelled(conn, run_id, claim_id, "unknown", late)
                budget.use_round(claim_id)  # reading this page was the claim's first search round
                claims[claim_id] = fields
                claim_source[claim_id] = source
            return claim_id

        def hand(claim_id: int) -> None:
            with self.db.connect() as conn:
                progress.handed(conn, run_id, claim_id)

        def check(claim_id: int) -> dict[str, Any]:
            claim, source = claims[claim_id], claim_source[claim_id]
            with claims_lock:
                late = bool(closed)
            if not late:
                with self.db.connect() as conn:
                    progress.checking(conn, run_id, claim_id)
            value = claim.get("value_text", "")
            try:
                result, problem = support_check(claim, source.text or "", self.nli)
            except NLIError as exc:
                log.warning("support check for claim %s failed: %s", claim_id, exc)
                result, problem = None, NLI_FAILED
            if problem and source.image_only and claim.get("kind") == "price":
                # The prices are in an image we never read, so any value given for one is a guess.
                problem, value = IMAGE_ONLY, UNKNOWN_VALUE
            if problem:
                label, reason = "unknown", problem
            else:
                label, reason = label_claim(
                    kind=str(claim.get("kind", "")),
                    value_text=value,
                    source_type=source.source_type,
                    source_url=source.url,
                    source_date=source.page_date,
                ).as_pair()
            support = result.as_dict() if result else {}
            with self.db.connect() as conn:
                updated = conn.execute(
                    "UPDATE claims SET label = %s, reason = %s, quote_found = %s, numbers_match = %s, "
                    "nli_score = %s, value_text = %s, amount = CASE WHEN %s THEN amount END "
                    "WHERE id = %s AND label IS NULL",
                    (
                        label,
                        reason,
                        support.get("quote_found"),
                        support.get("numbers_match"),
                        support.get("nli_score"),
                        value,
                        value != UNKNOWN_VALUE,
                        claim_id,
                    ),
                ).rowcount
                if updated:  # the same transaction, so the matrix and the progress view agree
                    progress.labelled(conn, run_id, claim_id, label, reason)
            if updated and problem is None:
                with claims_lock:
                    supported.add(claim_id)
            return {"label": label, "reason": reason, **support}

        failure = find_and_check_claims(
            run_id=run_id,
            page_intro=intro,
            page_text=first.text,
            llm=self.llm,
            hermes_home=self.hermes_home,
            record=record,
            check=check,
            read=read,
            fallbacks=self.llm_fallbacks,
            on_switch=lambda switch: record_switches(self.db, run_id, (switch,)),
            on_hand=hand,
            budget=budget,
        )
        stopped = budget.stopped_reason
        with claims_lock, self.db.connect() as conn:
            closed.append(stopped or NOT_CHECKED)
            # Every claim still without a label, including one whose check was cut off mid-way. A check that
            # lands later changes nothing: it only writes to claims with no label.
            unchecked = conn.execute(
                "UPDATE claims SET label = 'unknown', reason = %s WHERE run_id = %s AND label IS NULL "
                "RETURNING id",
                (closed[0], run_id),
            ).fetchall()
            for claim_id in sorted(r["id"] for r in unchecked):
                progress.labelled(conn, run_id, claim_id, "unknown", closed[0])
            with conn.cursor() as cur:
                cur.executemany(
                    "UPDATE claims SET rounds_used = %s WHERE id = %s",
                    [(budget.rounds_used(claim_id), claim_id) for claim_id in claims],
                )
            company = _usual_company(claims.values()) or host_of(url)
            placed = self._prices_no_page_shows(conn, run_id, company, list(sources.values()))
            # No claim came back: the price is still unknown, because the run stopped, every LLM failed, or
            # the archived copy (the only page there was) gave nothing.
            if not claims and not placed:
                reason = stopped or (NO_LLM if failure else None)
                if reason is None and first is not official:
                    reason = official.reason
                if reason:
                    self._unknown_price(conn, run_id, first.id, company, reason)
            self._settle(conn, run_id, supported, official.reason if first is not official else None)

    def _prices_no_page_shows(self, conn: Any, run_id: str, company: str, sources: list[_Source]) -> bool:
        """An unknown price for each page that asks visitors to contact sales, or shows its prices only in
        an image, when no price claim quotes it. Code adds these: no price is ever guessed for them."""
        placed = False
        for source in sources:
            if source.text is None or source.source_type == "third-party":
                continue
            reason = CONTACT_SALES if source.access_state == "contact sales" else None
            reason = IMAGE_ONLY if source.image_only else reason
            if reason is None:
                continue
            quoted = conn.execute(
                "SELECT 1 FROM claims WHERE source_id = %s AND kind = 'price' AND quote_found",
                (source.id,),
            ).fetchone()
            image_claim = conn.execute(
                "SELECT 1 FROM claims WHERE source_id = %s AND kind = 'price' AND reason = %s",
                (source.id, IMAGE_ONLY),
            ).fetchone()
            if not quoted and not image_claim:
                self._unknown_price(conn, run_id, source.id, company, reason)
                placed = True
        return placed

    def _settle(self, conn: Any, run_id: str, supported: set[int], official_failure: str | None) -> None:
        """Apply the label rules that compare claims (`labels.settle`) and store what changed."""
        rows = conn.execute(
            """SELECT c.id, c.company, c.kind, c.plan, c.value_text, c.amount, c.currency, c.billing, c.unit,
                      c.label, c.reason, s.source_type, s.url, s.page_date
               FROM claims c JOIN sources s ON s.id = c.source_id WHERE c.run_id = %s ORDER BY c.id""",
            (run_id,),
        ).fetchall()
        evidence = [
            Evidence(
                id=r["id"],
                company=r["company"],
                kind=r["kind"],
                plan=r["plan"],
                value_text=r["value_text"],
                amount=r["amount"],
                currency=r["currency"],
                billing=r["billing"],
                unit=r["unit"],
                supported=r["id"] in supported,
                label=r["label"],
                reason=r["reason"] or "",
                source_type=r["source_type"],
                source_url=r["url"],
                source_date=r["page_date"],
            )
            for r in rows
        ]
        settled = settle(evidence, official_failure)
        for e in evidence:  # a label that changed once claims were compared, such as conflicting or outdated
            s = settled[e.id]
            if (s.label, s.reason) != (e.label, e.reason):
                progress.labelled(conn, run_id, e.id, s.label, s.reason)
        with conn.cursor() as cur:
            cur.executemany(
                "UPDATE claims SET label = %s, reason = %s, replaced_by_id = %s WHERE id = %s",
                [(s.label, s.reason, s.replaced_by, claim_id) for claim_id, s in settled.items()],
            )

    def _unknown_price(self, conn: Any, run_id: str, source_id: int, company: str, reason: str) -> None:
        claim = {"company": company, "kind": "price", "value_text": UNKNOWN_VALUE}
        claim_id = self._add_claim(conn, run_id, source_id, claim, "unknown", reason)
        progress.labelled(conn, run_id, claim_id, "unknown", reason)

    @staticmethod
    def _add_source(
        conn: Any, run_id: str, url: str, access_state: str, source_type: str, day: date | None
    ) -> int:
        row = conn.execute(
            "INSERT INTO sources (run_id, url, source_type, access_state, page_date) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (run_id, url, source_type, access_state, day),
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
                """SELECT c.id, c.company, c.plan, c.kind, c.value_text, c.amount, c.currency, c.billing,
                          c.unit, c.quote, c.label, c.reason, c.replaced_by_id, c.quote_found,
                          c.numbers_match, c.nli_score, c.rounds_used, s.url AS source_url,
                          s.id AS source_id, s.source_type, s.access_state, s.read_at, s.page_date,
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


def _as_shown(fields: dict[str, Any]) -> dict[str, Any]:
    """The claim with its amount and currency read by code from the value as the page shows it, so a model
    that converted a currency or guessed an amount changes nothing. A price the page leaves to sales keeps
    no amount: any number the model gave for it is a guess."""
    fields = dict(fields)
    kind, value, quote = (
        str(fields.get("kind", "")),
        str(fields.get("value_text", "")),
        str(fields.get("quote", "")),
    )
    if is_contact_sales(kind, value, quote):
        return {**fields, "value_text": "Contact sales", "amount": None, "currency": None}
    amount, currency = amount_and_currency(value)
    return {**fields, "amount": Decimal(amount) if amount else None, "currency": currency}


def _usual_company(claims: Any) -> str | None:
    """The company most claims name, so a claim code adds lands in the same column."""
    names = Counter(str(c.get("company", "")) for c in claims if c.get("company"))
    return names.most_common(1)[0][0] if names else None


# Row columns that go into `support_check` or `source` rather than the claim's top level.
_NESTED = {
    *("quote_found", "numbers_match", "nli_score", "replaced_by_id", "amount"),
    *("source_id", "source_url", "source_type", "access_state", "read_at", "page_date", "has_saved_page"),
}


def _claim_out(row: dict[str, Any], citation: int) -> dict[str, Any]:
    """One claim for the API. `support_check` is what the evaluator agent did; empty until it has run.
    `source` is the cited page, for the citation side panel. `replaced_by` is the claim that replaces an
    outdated one. `amount` is a string, exactly as stored."""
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
        "page_date": row["page_date"].isoformat() if row["page_date"] else None,
        "has_saved_page": row["has_saved_page"],
    }
    return {
        **fields,
        "id": f"c{row['id']}",
        "amount": None if row["amount"] is None else str(row["amount"]),
        "replaced_by": f"c{row['replaced_by_id']}" if row["replaced_by_id"] else None,
        "citation": citation,
        "support_check": support,
        "source": source,
    }
