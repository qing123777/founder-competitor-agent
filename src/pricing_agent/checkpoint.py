"""The human checkpoint that ends a run, and the founder's follow-up messages about its evidence.

A finished run waits at the checkpoint until the founder presses "I've reviewed this" or types a decision.
A follow-up answered from the evidence already collected stays in the run; one that needs new search starts
a new run, which gets its own fresh limits because limits belong to a run.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any
from urllib.parse import urlparse

from pricing_agent import followup, no_price, usage
from pricing_agent.currency import CURRENCIES, Rates, convert
from pricing_agent.db import Database
from pricing_agent.provider_records import record_switches
from pricing_agent.providers import LLMConfig
from pricing_agent.review_cards import card_claims, cards
from pricing_agent.runs import RunService
from pricing_agent.unit_prices import unit_prices, worked_out_amounts

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS checkpoints (
    run_id UUID PRIMARY KEY REFERENCES runs (id) ON DELETE CASCADE,
    -- Empty when the founder pressed "I've reviewed this" without typing a decision.
    decision TEXT,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS followups (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('answer', 'new_run', 'off_topic', 'no_price')),
    answer TEXT NOT NULL,
    citations INTEGER[] NOT NULL DEFAULT '{}',
    new_run_id UUID REFERENCES runs (id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS followups_run ON followups (run_id);
"""

OFF_TOPIC_REPLY = (
    "That is outside this task. Ask me about the competitor pricing evidence above, or ask me to add a "
    "competitor."
)
NEED_URL_REPLY = "To add a competitor, give me the web address of its pricing page, starting with https://."
NEW_RUN_REPLY = "This needs a new search, so I started a new run for {url}. Open it to follow its progress."
NO_ANSWER_REPLY = "I could not answer that from the evidence collected. Try asking about one competitor."


class NotFound(Exception):
    pass


class RunNotFinished(Exception):
    pass


class SignedOff(Exception):
    """The founder signed off: review card answers can no longer change."""


class NoSuchAnswer(Exception):
    """The card or the source is not part of this run."""


class CheckpointService:
    def __init__(
        self,
        db: Database,
        runs: RunService,
        llm: LLMConfig,
        hermes_home: str,
        llm_fallbacks: tuple[LLMConfig, ...] = (),
        rates: Rates | None = None,
    ) -> None:
        self.db = db
        self.runs = runs
        self.llm = llm
        self.hermes_home = hermes_home
        self.llm_fallbacks = llm_fallbacks
        self.rates = rates or Rates(db, None)

    def init_schema(self) -> None:
        with self.db.connect() as conn:
            conn.execute(SCHEMA)
        self.rates.init_schema()

    def _finished_run(self, session_id: str, run_id: str) -> dict[str, Any]:
        run = self.runs.get(session_id=session_id, run_id=run_id)
        if run is None:
            raise NotFound
        if run["status"] == "running":
            raise RunNotFinished
        return run

    def review(self, *, session_id: str, run_id: str, currency: str | None = None) -> dict[str, Any]:
        """The run's review. With `currency`, unit prices and ranges are converted into it (the evidence
        matrix never is); an unknown currency raises `UnknownCurrency`."""
        run = self.runs.get(session_id=session_id, run_id=run_id)
        if run is None:
            raise NotFound
        shown = self._in_currency(run_id, unit_prices(run["claims"]), currency)
        offered = self.rates.url is not None
        with self.db.connect() as conn:
            checkpoint = conn.execute(
                "SELECT decision, reviewed_at FROM checkpoints WHERE run_id = %s", (run_id,)
            ).fetchone()
            rows = conn.execute(
                "SELECT id, question, kind, answer, citations, new_run_id FROM followups "
                "WHERE run_id = %s ORDER BY id",
                (run_id,),
            ).fetchall()
        return {
            "checkpoint": _checkpoint_out(checkpoint) if checkpoint else None,
            "followups": [_followup_out(r) for r in rows],
            "unit_prices": shown["unit_prices"],
            "ranges": shown["ranges"],
            # The chosen currency with its rates, their day and their source; None: as the pages show them.
            "currency": shown["currency"],
            "currencies": list(CURRENCIES) if offered else [],
            # The founder's answer on each card: a source id, or None to leave it in doubt.
            "cards": cards(run["claims"]),
        }

    def _in_currency(self, run_id: str, groups: list[dict[str, Any]], currency: str | None) -> dict[str, Any]:
        """`currency.convert` with the run's rates; an unknown currency raises `UnknownCurrency`."""
        # Conversion switched off (RATES_URL=off) is a choice, not a failure: no currency is offered.
        if self.rates.url is None:
            currency = None
        # Rates only when there is something to convert: no known unit price, no call to the service.
        figures = any(not p["unknown"] for group in groups for p in group["prices"])
        return convert(groups, currency, self.rates.for_run(run_id) if currency and figures else None)

    def answer_card(self, *, session_id: str, run_id: str, card_id: str, source_id: int | None) -> dict:
        """Save the founder's answer on one review card; answering again replaces it. Refused once the
        founder signed off, so the decision record keeps the answers it was signed with."""
        run = self._finished_run(session_id, run_id)
        found = card_claims(run["claims"], card_id)
        if found is None or (source_id is not None and source_id not in found.source_ids):
            raise NoSuchAnswer
        claim_ids = found.claim_ids
        with self.db.connect() as conn:
            if conn.execute("SELECT 1 FROM checkpoints WHERE run_id = %s", (run_id,)).fetchone():
                raise SignedOff
            conn.execute(
                "UPDATE claims SET founder_pick = %s WHERE run_id = %s AND id = ANY(%s)",
                (source_id, run_id, claim_ids),
            )
        run = self.runs.get(session_id=session_id, run_id=run_id)
        assert run is not None
        return next(c for c in cards(run["claims"]) if c["id"] == card_id)

    def check_in(self, *, session_id: str, run_id: str, decision: str | None) -> dict[str, Any]:
        """The founder pressed "I've reviewed this" (no decision) or typed one. The latest one counts."""
        self._finished_run(session_id, run_id)
        decision = (decision or "").strip() or None
        with self.db.connect() as conn:
            row = conn.execute(
                """INSERT INTO checkpoints (run_id, decision) VALUES (%s, %s)
                   ON CONFLICT (run_id) DO UPDATE SET decision = EXCLUDED.decision, reviewed_at = now()
                   RETURNING decision, reviewed_at""",
                (run_id, decision),
            ).fetchone()
        assert row is not None
        return _checkpoint_out(row)

    def ask(
        self, *, session_id: str, run_id: str, message: str, currency: str | None = None
    ) -> dict[str, Any]:
        """Answer a follow-up from the run's evidence. `currency` is the one the founder reads unit prices in:
        the model is shown them converted, and quoting one is quoting the evidence (bug #38). An unknown
        currency raises `UnknownCurrency`."""
        run = self._finished_run(session_id, run_id)
        claims = run["claims"]
        unit_price_groups = unit_prices(claims)
        all_citations: list[int] = [int(c["citation"]) for c in claims]
        new_run_id: str | None = None
        citations: list[int] = []

        if no_price.asks_for_own_price(message):
            kind, answer, citations = "no_price", no_price.POINTER_TO_EVIDENCE, all_citations
        else:
            shown = self._in_currency(run_id, unit_price_groups, currency)
            history = self.review(session_id=session_id, run_id=run_id)["followups"]
            prompt = followup.evidence_prompt(
                run["product_description"], claims, history, message, shown["unit_prices"]
            )
            with usage.counting(usage.RunUsage(self.db, run_id)):  # a follow-up's calls count to its run
                choice, text = followup.choose(
                    llm=self.llm,
                    fallbacks=self.llm_fallbacks,
                    hermes_home=self.hermes_home,
                    prompt=prompt,
                    # Stored with the run the follow-up belongs to, next to the run's own switches.
                    on_switch=lambda switch: record_switches(self.db, run_id, (switch,)),
                )
            if choice.tool == "off_topic":
                kind, answer = "off_topic", OFF_TOPIC_REPLY
            elif choice.tool == "start_new_search":
                kind = "new_run"
                url = str(choice.args.get("competitor_url", "")).strip()
                if _is_web_address(url):
                    new_run_id = self.runs.start(
                        session_id=session_id,
                        product_description=run["product_description"],
                        competitor_url=url,
                    )
                    answer = NEW_RUN_REPLY.format(url=url)
                else:
                    answer = NEED_URL_REPLY
            else:
                kind = "answer"
                answer = str(choice.args.get("answer") or text).strip() or NO_ANSWER_REPLY
                asked = choice.args.get("citations") or []
                asked_ids = {_as_int(a) for a in (asked if isinstance(asked, list) else [asked])}
                citations = [c for c in all_citations if c in asked_ids]
            evidence = [f"{c['value_text']} {c.get('quote', '')}" for c in claims]
            evidence += worked_out_amounts(unit_price_groups)
            # Figures converted into the founder's currency count only when quoted in it (bug #38).
            target = shown["currency"]["code"] if shown["currency"] and shown["currency"]["rates"] else None
            converted = (target, worked_out_amounts(shown["unit_prices"])) if target else None
            if no_price.suggests_a_price(answer, evidence, converted):
                log.warning("follow-up reply suggested a price and was replaced: %r", answer)
                kind, answer = "no_price", no_price.POINTER_TO_EVIDENCE
                citations = all_citations

        with self.db.connect() as conn:
            row = conn.execute(
                """INSERT INTO followups (run_id, question, kind, answer, citations, new_run_id)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   RETURNING id, question, kind, answer, citations, new_run_id""",
                (run_id, message, kind, answer, citations, new_run_id),
            ).fetchone()
        assert row is not None
        return _followup_out(row)


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _is_web_address(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and len(url) <= 2000


def _checkpoint_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"decision": row["decision"], "reviewed_at": row["reviewed_at"].isoformat()}


def _followup_out(row: dict[str, Any]) -> dict[str, Any]:
    new_run = row["new_run_id"]
    return {
        "id": f"f{row['id']}",
        "question": row["question"],
        "kind": row["kind"],
        "answer": row["answer"],
        "citations": list(row["citations"] or []),
        "new_run_id": str(new_run) if isinstance(new_run, uuid.UUID) else new_run,
    }
