"""Run: the entry point and main test seam. A founder's request in, labelled claims out."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from psycopg.types.json import Jsonb

from pricing_agent import progress, scope_gate, usage
from pricing_agent.access_policy import TERMS_BLOCKED
from pricing_agent.agent import (
    ClaimRefused,
    Question,
    UnknownSource,
    find_and_check_claims,
    find_competitors,
)
from pricing_agent.billing import billing_on_page
from pricing_agent.citations import canonical_page_url
from pricing_agent.crosscheck import (
    AGAINST,
    NEWER_SOURCE,
    cross_check_need,
    evidence_from,
    is_newer,
)
from pricing_agent.db import Database
from pricing_agent.evaluator import support_check
from pricing_agent.fetching import ROBOTS
from pricing_agent.includes import FEATURE_CAP, as_included, feature_cap_reached, plan_key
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
from pricing_agent.limits import ROUND_CAP, RunBudget, RunLimits
from pricing_agent.pages import (
    NoSuchSentences,
    excerpt,
    html_to_markdown,
    needs_javascript,
    page_date,
    price_amount_and_currency,
    price_only_in_image,
    quote_from,
    shows_a_price,
)
from pricing_agent.proposal import (
    MAX_COMPETITORS,
    MAX_EXPANSION_CANDIDATES,
    Candidate,
    host,
    parse_tags,
    rank,
)
from pricing_agent.provider_records import list_switches, record_switches
from pricing_agent.providers import NLI, Archive, Fetcher, FetchError, LLMConfig, NLIError, NoArchive
from pricing_agent.search import SearchChain, SearchError
from pricing_agent.unit_prices import normal_unit

log = logging.getLogger(__name__)

COMPETITOR_QUESTION = "Are these the competitors to compare? Confirm them, or remove, add or replace some."
NO_SEARCH = "No web search provider is configured"
NO_PROPOSAL = "We couldn't find any close competitors. Add the ones you'd like to compare below."
OUTSIDE_SCOPE = (
    "This is outside what I cover: I compare the prices of AI agent products, and yours does not look like "
    "one. If an AI does the work in your product, say so in your description and start a new run."
)
NONE_LIKE_IT = "Web search found no company like yours. Add the competitors you want compared."
FOUNDER = "founder"


@dataclass(frozen=True)
class Competitor:
    """One competitor the price search reads: its pricing page, and its name when the founder confirmed it
    (a run started on a bare pricing page has none, so the model's company name is kept)."""

    pricing_url: str
    name: str | None = None
    origin: str = FOUNDER


class NotFound(Exception):
    pass


class NotAwaitingAnswer(Exception):
    """The question is not waiting for the founder: it was answered already, or its agent stopped waiting."""


class InvalidAnswer(ValueError):
    """The answer is not one of the options, and not typed as "Other"."""


DIRECTION_KIND = "direction"
MAX_ANSWER_CHARS = 500


def limit_reached_message(limit: int) -> str:
    return (
        f"The run has already asked {limit} direction questions (the competitor list counted as one). "
        "Decide yourself and go on."
    )


NO_ANSWER = "The founder did not answer. Decide yourself and go on."


@dataclass
class _Waiting:
    """A question an agent waits on, until the founder answers it."""

    run_id: str
    options: tuple[str, ...]
    default_option: str | None
    answered: threading.Event
    answer: str | None = None
    other: bool = False


class NotAwaitingConfirmation(Exception):
    """The run is not waiting for the founder to confirm its competitors (already confirmed, or still
    proposing)."""


class SearchExpansionUnavailable(Exception):
    """The proposal cannot start another candidate search: it is not waiting, already ran, or is running."""


class SearchExpansionInProgress(Exception):
    """The founder tried to confirm competitors while an additional candidate search was still running."""


NO_LLM = "No language model could read the page: every provider failed"
INTERRUPTED = "The server restarted before the run finished"
NOT_CHECKED = "The evaluator agent did not check the claim"
NOT_CHECKED_ERROR = "Not checked: the run stopped on an error"  # a competitor's step card (#41)
SENT_BACK = "Sent back by the evaluator agent"
NLI_FAILED = "The support check could not run"
NOT_READ = "Read this page with read_page before recording a claim from it"
UNKNOWN_VALUE = "Unknown"
NO_TEXT = "The page shows no text without JavaScript, so its prices could not be read"
NO_PRICE = "No price was recorded from the page"
# Steps the run's code takes itself, as the run's usage names them (#43).
OPEN_PAGE = "open_page"
READ_SAVED_PAGE = "read_saved_page"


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
        max_competitor_workers: int = 3,
        preflight_candidates: bool = False,
        llm_fallbacks: tuple[LLMConfig, ...] = (),
        archive: Archive | None = None,
        search: SearchChain | None = None,
    ) -> None:
        self.db = db
        self.limits = limits
        self.max_competitor_workers = max(1, max_competitor_workers)
        self.preflight_candidates = preflight_candidates
        self.fetcher = fetcher
        self.llm = llm
        self.nli = nli
        self.hermes_home = hermes_home
        self.llm_fallbacks = llm_fallbacks
        self.archive = archive or NoArchive()
        self.search = search
        self._waiting: dict[int, _Waiting] = {}  # question id -> the question an agent waits on
        self._asking = threading.Lock()  # guards `_waiting` and `_ask_locks`, never held during a query
        self._ask_locks: dict[str, threading.Lock] = {}  # run id -> its lock for counting questions

    def fail_interrupted_runs(self) -> None:
        """Run threads do not survive a restart, so a run still searching or proposing at startup was cut
        off. A run waiting for the founder's confirmation keeps waiting: its proposal is in Postgres."""
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE runs SET status = 'failed', error = %s, finished_at = now() "
                "WHERE status IN ('running', 'proposing')",
                (INTERRUPTED,),
            )

    def start(self, *, session_id: str, product_description: str, competitor_url: str | None = None) -> str:
        """Start a run. From a description alone, the main agent first proposes competitors and the run
        waits for the founder to confirm them; no price search starts before that. With `competitor_url`
        (a follow-up that names a competitor's pricing page) the founder already chose: the search starts."""
        run_id = str(uuid.uuid4())
        status = "running" if competitor_url else "proposing"
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO runs (id, session_id, product_description, status) VALUES (%s, %s, %s, %s)",
                (run_id, session_id, product_description, status),
            )
        if competitor_url:
            work, args = self._execute, (run_id, [Competitor(competitor_url)], RunBudget(self.limits))
        else:
            work, args = self._propose, (run_id, product_description)
        threading.Thread(target=work, args=args, daemon=True).start()
        return run_id

    # ---- the competitor proposal ----

    def _propose(self, run_id: str, description: str) -> None:
        """The main agent proposes competitors; code ranks them. The run then always waits for the founder,
        who can add competitors even when none could be proposed."""
        with usage.counting(usage.RunUsage(self.db, run_id)):
            self._propose_counted(run_id, description)

    def _propose_counted(self, run_id: str, description: str) -> None:
        budget = RunBudget(self.limits)
        # The scope gate, before any web search (ADR 0010). None means it could not answer: fail open, so a
        # model error never blocks a run, and the main agent's own `ai_agent` reading below still applies.
        try:
            verdict = scope_gate.check(description, self.llm, self.llm_fallbacks)
        except Exception:
            log.exception("run %s: the scope gate failed; searching anyway", run_id)
            verdict = None
        if verdict is not None and not verdict.in_scope:
            log.info("run %s: outside scope before any search: %s", run_id, verdict.reason)
            self._finish_proposal(
                run_id, [], [], scope_gate.outside_scope_note(description, verdict.reason), budget, True
            )
            return
        # The product's tags, the ranked candidates, and whether the product is an AI agent.
        proposed: list[tuple[list[tuple[str, str]], list[Candidate], bool]] = []
        note = None
        try:
            searched: set[str] = set()
            searched_lock = threading.Lock()

            def search(query: str) -> list[dict[str, str]]:
                if self.search is None:
                    raise SearchError(NO_SEARCH)
                try:
                    result = self.search.search(query, 5)
                except SearchError as exc:
                    record_switches(self.db, run_id, exc.switches)
                    raise
                record_switches(self.db, run_id, result.switches)
                with searched_lock:
                    searched.update(host(hit.url) for hit in result.hits)
                return [{"title": h.title, "url": h.url, "snippet": h.snippet} for h in result.hits]

            def propose(args: dict[str, Any]) -> int:
                product_tags = parse_tags(args.get("product_tags"))
                # Outside the service only when the model says so.
                ai_agent = args.get("ai_agent") is not False
                with searched_lock:
                    hosts = set(searched)
                ranked = []
                if ai_agent:
                    ranked = rank(product_tags, args.get("competitors") or [], hosts)
                proposed.append((product_tags, ranked, ai_agent))
                return min(len(ranked), MAX_COMPETITORS)

            failure = find_competitors(
                run_id=run_id,
                product_description=description,
                llm=self.llm,
                hermes_home=self.hermes_home,
                search=search,
                propose=propose,
                budget=budget,
                fallbacks=self.llm_fallbacks,
                on_switch=lambda switch: record_switches(self.db, run_id, (switch,)),
                on_tool=progress.ToolSteps(self.db, run_id),
            )
            if failure:
                log.warning("run %s: the competitor proposal failed: %s", run_id, failure)
        except Exception:  # the founder can still add competitors by hand
            log.exception("run %s: the competitor proposal failed", run_id)
        product_tags, ranked, ai_agent = proposed[0] if proposed else ([], [], True)
        expansion_count = 0
        expansion_added = 0
        if self.preflight_candidates and ai_agent:
            ranked = self._preflight_candidates(run_id, ranked)
            readable = [candidate for candidate in ranked if candidate.access_state == "readable"]
            # One bounded extra discovery pass: it can add at most ten candidates, and the shared run
            # budget still caps its model/search work. This happens before the founder confirms anything.
            if len(readable) < MAX_COMPETITORS and product_tags and budget.limit_reached() is None:
                try:
                    added = self._expand_competitors_counted(
                        run_id=run_id,
                        description=description,
                        product_tags=product_tags,
                        existing=[candidate.as_dict() for candidate in ranked],
                        budget=budget,
                    )
                    checked = self._preflight_candidates(run_id, added)
                    ranked = [*ranked, *checked]
                    expansion_count = 1
                    expansion_added = sum(c.access_state == "readable" for c in checked)
                except Exception:
                    log.exception("run %s: automatic competitor expansion failed", run_id)
        if not proposed:
            note = NO_PROPOSAL  # the agent never proposed: no reading of the product to judge by
        elif not ai_agent:
            note = OUTSIDE_SCOPE
        elif not ranked:  # also when the product has no "does" tag
            note = NONE_LIKE_IT
        elif self.preflight_candidates:
            readable_count = sum(candidate.access_state == "readable" for candidate in ranked)
            if readable_count < MAX_COMPETITORS:
                note = (
                    f"We could open only {readable_count} candidate page"
                    f"{'s' if readable_count != 1 else ''} after one extra search. "
                    "You can still add or replace competitors before continuing."
                )
        competitors = [c.as_dict() for c in ranked]
        self._finish_proposal(
            run_id,
            product_tags,
            competitors,
            note,
            budget,
            not ai_agent,
            expansion_count,
            expansion_added,
        )

    def _preflight_candidates(self, run_id: str, candidates: list[Candidate]) -> list[Candidate]:
        """Check candidate links without extracting prices. Results keep their ranking; inaccessible ones
        remain in the proposal with the exact stored reason and their original link."""
        if not candidates:
            return []

        def check(candidate: Candidate) -> Candidate:
            usage.count_service(usage.PAGES)
            try:
                page = self.fetcher.fetch(canonical_page_url(candidate.pricing_url))
            except FetchError as exc:
                record_switches(self.db, run_id, exc.switches)
                candidate.access_state = exc.access_state
                candidate.access_reason = exc.reason
            else:
                record_switches(self.db, run_id, page.switches)
                candidate.access_state = "readable"
                candidate.access_reason = None
            return candidate

        workers = min(self.max_competitor_workers, len(candidates))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="candidate-preflight") as pool:
            futures = []
            for candidate in candidates:
                context = copy_context()
                futures.append(pool.submit(context.run, check, candidate))
            return [future.result() for future in futures]

    def _finish_proposal(
        self,
        run_id: str,
        product_tags: list[tuple[str, str]],
        competitors: list[dict[str, Any]],
        note: str | None,
        budget: RunBudget,
        outside_scope: bool,
        expansion_count: int = 0,
        expansion_added: int = 0,
    ) -> None:
        try:
            self._store_proposal(
                run_id,
                product_tags,
                competitors,
                note,
                budget,
                outside_scope,
                expansion_count,
                expansion_added,
            )
        except Exception as exc:  # the run must always end, with the reason recorded
            log.exception("run %s: could not store the proposal", run_id)
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE runs SET status = 'failed', error = %s, finished_at = now() WHERE id = %s",
                    (f"{type(exc).__name__}: {exc}", run_id),
                )

    def _store_proposal(
        self,
        run_id: str,
        product_tags: list[tuple[str, str]],
        competitors: list[dict[str, Any]],
        note: str | None,
        budget: RunBudget,
        outside_scope: bool = False,
        expansion_count: int = 0,
        expansion_added: int = 0,
    ) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO proposals (run_id, product_tags, competitors, note, outside_scope, "
                "search_expansion_status, search_expansion_count, search_expansion_added) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    run_id,
                    Jsonb([{"kind": k, "value": v} for k, v in product_tags]),
                    Jsonb(competitors),
                    note,
                    outside_scope,
                    "done" if expansion_count else "idle",
                    expansion_count,
                    expansion_added,
                ),
            )
            # Confirming the list is the run's first direction question.
            conn.execute(
                "INSERT INTO direction_questions (run_id, kind, question, options) VALUES (%s, %s, %s, %s)",
                (
                    run_id,
                    "competitors",
                    COMPETITOR_QUESTION,
                    Jsonb(
                        [c["name"] for c in competitors if c.get("access_state") in (None, "readable")][
                            :MAX_COMPETITORS
                        ]
                    ),
                ),
            )
            conn.execute(
                "UPDATE runs SET status = 'awaiting_confirmation', run_seconds = %s, tool_calls = %s, "
                "direction_questions = (SELECT count(*) FROM direction_questions WHERE run_id = %s) "
                "WHERE id = %s",
                (round(budget.elapsed(), 3), budget.tool_calls, run_id, run_id),
            )

    def expand_competitors(self, *, session_id: str, run_id: str) -> None:
        """Run one real additional discovery pass and append up to ten new, deduplicated candidates."""
        try:
            uuid.UUID(run_id)
        except ValueError:
            raise NotFound from None
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT r.product_description, r.status, r.run_seconds, r.tool_calls, "
                "p.product_tags, p.competitors, p.search_expansion_status, p.search_expansion_count "
                "FROM runs r JOIN proposals p ON p.run_id = r.id "
                "WHERE r.id = %s AND r.session_id = %s FOR UPDATE OF p",
                (run_id, session_id),
            ).fetchone()
            if row is None:
                raise NotFound
            if (
                row["status"] != "awaiting_confirmation"
                or row["search_expansion_status"] == "running"
                or row["search_expansion_count"] > 0
            ):
                raise SearchExpansionUnavailable
            conn.execute(
                "UPDATE proposals SET search_expansion_status = 'running', search_expansion_error = NULL "
                "WHERE run_id = %s",
                (run_id,),
            )

        budget = RunBudget(
            self.limits, spent_seconds=row["run_seconds"] or 0, spent_tool_calls=row["tool_calls"] or 0
        )
        try:
            with usage.counting(usage.RunUsage(self.db, run_id)):
                added = self._expand_competitors_counted(
                    run_id=run_id,
                    description=row["product_description"],
                    product_tags=[(t["kind"], t["value"]) for t in row["product_tags"]],
                    existing=list(row["competitors"] or []),
                    budget=budget,
                )
                if self.preflight_candidates:
                    added = self._preflight_candidates(run_id, added)
            with self.db.connect() as conn:
                current = conn.execute(
                    "SELECT competitors FROM proposals WHERE run_id = %s FOR UPDATE", (run_id,)
                ).fetchone()
                if current is None:
                    raise NotFound
                combined = list(current["competitors"] or []) + [candidate.as_dict() for candidate in added]
                readable_added = sum(candidate.access_state in (None, "readable") for candidate in added)
                conn.execute(
                    "UPDATE proposals SET competitors = %s, search_expansion_status = 'done', "
                    "search_expansion_count = search_expansion_count + 1, search_expansion_added = %s "
                    "WHERE run_id = %s",
                    (Jsonb(combined), readable_added, run_id),
                )
                conn.execute(
                    "UPDATE runs SET run_seconds = %s, tool_calls = %s, limit_reached = %s WHERE id = %s",
                    (round(budget.elapsed(), 3), budget.tool_calls, budget.stopped_reason, run_id),
                )
        except Exception as exc:
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE proposals SET search_expansion_status = 'error', search_expansion_error = %s "
                    "WHERE run_id = %s",
                    (f"{type(exc).__name__}: {exc}", run_id),
                )
                conn.execute(
                    "UPDATE runs SET run_seconds = %s, tool_calls = %s, limit_reached = %s WHERE id = %s",
                    (round(budget.elapsed(), 3), budget.tool_calls, budget.stopped_reason, run_id),
                )
            raise

    def _expand_competitors_counted(
        self,
        *,
        run_id: str,
        description: str,
        product_tags: list[tuple[str, str]],
        existing: list[dict[str, Any]],
        budget: RunBudget,
    ) -> list[Candidate]:
        searched: set[str] = set()
        searched_lock = threading.Lock()

        def search(query: str) -> list[dict[str, str]]:
            if self.search is None:
                raise SearchError(NO_SEARCH)
            try:
                result = self.search.search(query, MAX_EXPANSION_CANDIDATES)
            except SearchError as exc:
                record_switches(self.db, run_id, exc.switches)
                raise
            record_switches(self.db, run_id, result.switches)
            with searched_lock:
                searched.update(host(hit.url) for hit in result.hits)
            return [{"title": h.title, "url": h.url, "snippet": h.snippet} for h in result.hits]

        found: list[Candidate] = []

        def propose(args: dict[str, Any]) -> int:
            with searched_lock:
                hosts = set(searched)
            found.extend(
                rank(
                    product_tags,
                    args.get("competitors") or [],
                    hosts,
                    limit=MAX_EXPANSION_CANDIDATES,
                    excluded_hosts={
                        host(str(c.get("website") or c.get("pricing_url") or "")) for c in existing
                    },
                    excluded_names={str(c.get("name") or "") for c in existing},
                )
            )
            return len(found)

        excluded = ", ".join(c.get("name") or host(c.get("pricing_url") or "") for c in existing)
        tags = ", ".join(f"{kind}:{value}" for kind, value in product_tags)
        task = (
            "Find 8 to 10 additional competitors for this product. Run a new web search, then call "
            "propose_competitors once with only new candidates. Do not repeat these existing candidates: "
            f"{excluded or 'none'}. Keep the established product tags unchanged: {tags or 'none'}."
        )
        failure = find_competitors(
            run_id=run_id,
            product_description=description,
            llm=self.llm,
            hermes_home=self.hermes_home,
            search=search,
            propose=propose,
            budget=budget,
            fallbacks=self.llm_fallbacks,
            on_switch=lambda switch: record_switches(self.db, run_id, (switch,)),
            task=task,
            session_kind="expansion",
        )
        if failure:
            log.warning("run %s: competitor search expansion failed: %s", run_id, failure)
        return found

    def confirm(self, *, session_id: str, run_id: str, competitors: Sequence[dict[str, Any]]) -> None:
        """The founder's answer to the competitor question: the list as proposed (one click) or edited.
        Starts the price search on exactly these competitors."""
        try:
            uuid.UUID(run_id)
        except ValueError:
            raise NotFound from None
        with self.db.connect() as conn:
            run = conn.execute(
                "SELECT status, run_seconds, tool_calls FROM runs "
                "WHERE id = %s AND session_id = %s FOR UPDATE",
                (run_id, session_id),
            ).fetchone()
            if run is None:
                raise NotFound
            if run["status"] != "awaiting_confirmation":
                raise NotAwaitingConfirmation
            row = conn.execute(
                "SELECT competitors, search_expansion_status FROM proposals WHERE run_id = %s", (run_id,)
            ).fetchone()
            if row and row["search_expansion_status"] == "running":
                raise SearchExpansionInProgress
            shown: list[dict[str, Any]] = row["competitors"] if row else []
            chosen = [_confirmed(item, shown) for item in competitors]
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO run_competitors (run_id, position, name, pricing_url, origin) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    [(run_id, i, c.name, c.pricing_url, c.origin) for i, c in enumerate(chosen)],
                )
            changed = [(c.name, c.pricing_url) for c in chosen] != [
                (s["name"], s["pricing_url"]) for s in shown[:MAX_COMPETITORS]
            ]
            conn.execute(
                "UPDATE direction_questions SET answer = %s, changed_search = %s, answered_at = now() "
                "WHERE run_id = %s AND kind = 'competitors' AND answered_at IS NULL",
                (Jsonb([c.name for c in chosen]), changed, run_id),
            )
            conn.execute("UPDATE runs SET status = 'running' WHERE id = %s", (run_id,))
        # The search goes on from what proposing used; the founder's time to confirm is not counted.
        budget = RunBudget(
            self.limits, spent_seconds=run["run_seconds"] or 0, spent_tool_calls=run["tool_calls"] or 0
        )
        threading.Thread(target=self._execute, args=(run_id, chosen, budget), daemon=True).start()

    # ---- direction questions ----

    def _ask(self, run_id: str, budget: RunBudget, question: Question) -> dict[str, Any]:
        """Show one direction question to the founder and wait for the answer. Returns what the agent is told.

        At most `max_direction_questions` per run, the competitor confirmation counted: code refuses the
        next one. The founder's waiting time is not the run's time (`RunBudget.begin_wait`)."""
        stored = self._store_question(run_id, budget.limits.max_direction_questions, question)
        if isinstance(stored, str):
            return {"error": stored}
        question_id, waiting = stored
        budget.begin_wait()
        try:
            end = time.monotonic() + budget.limits.max_question_wait_seconds
            while not waiting.answered.is_set() and not budget.stopped_reason and time.monotonic() < end:
                waiting.answered.wait(0.1)
        finally:
            budget.end_wait()
        with self._asking:  # an answer that came in just now wins over the timeout
            self._waiting.pop(question_id, None)
            answer, other = waiting.answer, waiting.other
        if answer is None:  # nobody answered in time, or the run stopped
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE direction_questions SET changed_search = false, answered_at = now() "
                    "WHERE id = %s AND answered_at IS NULL",
                    (question_id,),
                )
            return {"error": NO_ANSWER}
        return {"answer": answer, "other": other}

    def _store_question(self, run_id: str, limit: int, question: Question) -> tuple[int, _Waiting] | str:
        """Count, store and register one question, or return why code refuses it. One lock per run keeps
        the count and the insert together without holding up other runs."""
        with self._asking:
            run_lock = self._ask_locks.setdefault(run_id, threading.Lock())
        with run_lock, self.db.connect() as conn:
            row = conn.execute(
                "SELECT count(*) AS n FROM direction_questions WHERE run_id = %s", (run_id,)
            ).fetchone()
            asked = row["n"] if row else 0
            if asked >= limit:
                return limit_reached_message(limit)
            inserted = conn.execute(
                "INSERT INTO direction_questions (run_id, kind, question, options, asked_by, claim_id, "
                "default_option) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (
                    run_id,
                    DIRECTION_KIND,
                    question.question,
                    Jsonb(list(question.options)),
                    question.asked_by,
                    question.claim_id,
                    question.default_option,
                ),
            ).fetchone()
            question_id = inserted["id"] if inserted else 0
            conn.execute("UPDATE runs SET direction_questions = %s WHERE id = %s", (asked + 1, run_id))
        waiting = _Waiting(run_id, question.options, question.default_option, threading.Event())
        with self._asking:
            self._waiting[question_id] = waiting
        return question_id, waiting

    def answer_question(
        self, *, session_id: str, run_id: str, question_id: int, answer: str, other: bool
    ) -> None:
        """The founder's answer to a waiting question: one of its options, or typed text ("Other")."""
        try:
            uuid.UUID(run_id)
        except ValueError:
            raise NotFound from None
        text = answer.strip()
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT q.id FROM direction_questions q JOIN runs r ON r.id = q.run_id "
                "WHERE q.id = %s AND q.run_id = %s AND r.session_id = %s AND q.kind = %s",
                (question_id, run_id, session_id, DIRECTION_KIND),
            ).fetchone()
        if row is None:
            raise NotFound
        with self._asking:
            waiting = self._waiting.get(question_id)
            if waiting is None or waiting.answer is not None:
                raise NotAwaitingAnswer
            if not text or len(text) > MAX_ANSWER_CHARS or (not other and text not in waiting.options):
                raise InvalidAnswer
            waiting.answer, waiting.other = text, other  # claimed: a timeout now returns this answer
        changed = other or text != waiting.default_option
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE direction_questions SET answer = %s, other = %s, changed_search = %s, "
                "answered_at = now() WHERE id = %s",
                (Jsonb(text), other, changed, question_id),
            )
        waiting.answered.set()

    def _founders_answers(self, run_id: str) -> str:
        """What the founder answered so far, for an agent that starts on a later page."""
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT question, answer FROM direction_questions "
                "WHERE run_id = %s AND kind = %s AND answer IS NOT NULL ORDER BY id",
                (run_id, DIRECTION_KIND),
            ).fetchall()
        if not rows:
            return ""
        lines = "\n".join(f"- {r['question']} {r['answer']}" for r in rows)
        return f"\n\nThe founder's answers to your direction questions so far:\n{lines}"

    # ---- the price search ----

    def _execute(self, run_id: str, competitors: Sequence[Competitor], budget: RunBudget) -> None:
        with usage.counting(usage.RunUsage(self.db, run_id)):
            self._execute_counted(run_id, competitors, budget)

    def _execute_counted(self, run_id: str, competitors: Sequence[Competitor], budget: RunBudget) -> None:
        try:
            product = self._founders_product(run_id)
            steps = progress.ToolSteps(self.db, run_id)  # one numbering for the whole search
            self._search_competitors(run_id, competitors, budget, product, steps)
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

    def _search_competitors(
        self,
        run_id: str,
        competitors: Sequence[Competitor],
        budget: RunBudget,
        product: str,
        steps: progress.ToolSteps,
    ) -> None:
        """Search independent competitor pages concurrently, within one run's shared safeguards."""
        # Give each worker a fixed, fair part of the remaining tool calls. The model transport still
        # enforces the shared provider pace, and RunBudget remains the run-wide deadline and call backstop.
        shares = budget.split(len(competitors))
        workers = min(self.max_competitor_workers, len(competitors))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="competitor") as pool:
            futures = []
            for part, (competitor, share) in enumerate(zip(competitors, shares, strict=True)):
                known = product + self._founders_answers(run_id)
                context = copy_context()  # keep this run's usage meter in our own worker thread
                futures.append(
                    pool.submit(
                        context.run,
                        self._search_and_check,
                        run_id,
                        competitor,
                        share,
                        part,
                        known,
                        steps,
                    )
                )
            # Inspect in confirmed order so a simultaneous failure is reported deterministically. The
            # executor waits for every competitor before the run is marked done or failed.
            for future in futures:
                future.result()

    def _founders_product(self, run_id: str) -> str:
        """The founder's description and, once proposed, the product's tags: the main agent picks each plan's
        key features by their overlap with these."""
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT r.product_description, p.product_tags FROM runs r "
                "LEFT JOIN proposals p ON p.run_id = r.id WHERE r.id = %s",
                (run_id,),
            ).fetchone()
        if row is None:
            return ""
        text = f"The founder's product: {row['product_description']}"
        tags = ", ".join(f"{t['kind']}: {t['value']}" for t in row["product_tags"] or [])
        return f"{text} (tags: {tags})" if tags else text

    # ---- pages ----

    def _save_page(self, run_id: str, url: str, source_type: str, html: str, day: date | None) -> _Source:
        """Save a page the run read. A page that sends visitors to sales and states no amount gets the
        access state "contact sales"; one whose prices seem to be only in an image is marked for the label
        rules, since images are never read."""
        url = canonical_page_url(url)
        # PostgreSQL text values reject NUL bytes. Some live pages embed them in scripts or generated
        # payloads, but they carry no useful HTML or Markdown meaning, so remove them before conversion
        # and before retaining the raw page.
        html = html.replace("\x00", "")
        text = html_to_markdown(html)
        # drawn by JavaScript, which we never run: nothing for an agent to read
        if needs_javascript(text, html):
            with self.db.connect() as conn:
                source_id = self._add_source(conn, run_id, url, "javascript only", source_type, day)
            return _Source(source_id, url, source_type, "javascript only", day, reason=NO_TEXT)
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
        url = canonical_page_url(url)
        usage.count_service(usage.PAGES)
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

    def _pending_question(self, questions: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
        with self._asking:
            waiting = [q for q in questions if q["id"] in self._waiting and q["answer"] is None]
        if not waiting:
            return None
        q = waiting[0]
        return {k: q[k] for k in ("id", "question", "options", "asked_by")}

    def _first_page(self, run_id: str, url: str) -> tuple[_Source, _Source | None, str]:
        """The competitor's own page, or when it cannot be read (and the site does not ask agents to stay
        away), the newest archived copy of it. Returns the official source, the page the main agent reads
        (None when there is nothing to read) and how that page is introduced to it."""
        url = canonical_page_url(url)
        official = self._fetch_page(run_id, url, "official")
        if official.text is not None:
            return official, official, f"Saved page from {url}"
        copy = None if official.reason in {ROBOTS, TERMS_BLOCKED} else self.archive.latest(url)
        if copy is None:
            return official, None, ""
        usage.count_service(usage.WAYBACK)
        archived = self._save_page(run_id, copy.url, "archived copy", copy.html, copy.captured)
        intro = (
            f"The page {url} could not be read ({official.reason}). Archived copy of it, taken "
            f"{copy.captured.isoformat()}, saved from {copy.url}"
        )
        return official, archived, intro

    # ---- the run ----

    def _search_and_check(
        self,
        run_id: str,
        competitor: Competitor,
        budget: RunBudget,
        part: int = 0,
        product: str = "",
        run_steps: progress.ToolSteps | None = None,
    ) -> None:
        """Search and check one competitor's prices. Its steps stream live before any claim exists, and its
        end is a step too, saying how it ended (#41)."""
        name = competitor.name or host_of(competitor.pricing_url)
        steps = (run_steps or progress.ToolSteps(self.db, run_id)).for_competitor(name)
        ended = NOT_CHECKED_ERROR
        try:
            ended = self._search_and_check_one(run_id, competitor, name, budget, part, product, steps)
        finally:
            steps.competitor_done(ended)

    def _search_and_check_one(
        self,
        run_id: str,
        competitor: Competitor,
        name: str,
        budget: RunBudget,
        part: int,
        product: str,
        steps: progress.ToolSteps,
    ) -> str:
        """Returns how the competitor's search ended, for its step card."""
        url = canonical_page_url(competitor.pricing_url)
        if stopped_before := budget.limit_reached():
            # An earlier competitor used up the run's limits: its page is not even fetched.
            with self.db.connect() as conn:
                source_id = self._add_source(conn, run_id, url, "unreachable", "official", None)
                self._unknown_price(conn, run_id, source_id, name, stopped_before, name)
            return f"Not checked: {stopped_before[0].lower()}{stopped_before[1:]}"
        with steps.step(progress.opening_caption(url), OPEN_PAGE) as opening:
            official, first, intro = self._first_page(run_id, url)
            if first is None or first.text is None:
                opening.failed()
        if first is None or first.text is None:
            with self.db.connect() as conn:
                self._unknown_price(conn, run_id, official.id, name, official.reason or NO_LLM, name)
            return progress.unavailable_caption(official.reason or NO_LLM)
        if competitor.name:
            intro = f"Competitor: {competitor.name}. {intro}"
        if product:
            intro = f"{product}\n\n{intro}"

        sources: dict[str, _Source] = {official.url: official, first.url: first}
        reading = [first]  # the page the main agent's claims come from unless they name another
        claims: dict[int, dict[str, Any]] = {}
        claim_source: dict[int, _Source] = {}
        supported: set[int] = set()
        failed: set[int] = set()  # checked and not supported: such a feature takes none of the 5 places
        closed: list[str] = []  # set once the run has wrapped up; a late claim then starts out unknown
        claims_lock = threading.Lock()
        # read_page may run several at a time: each address is fetched and saved once, under its own lock.
        page_locks: dict[str, threading.Lock] = {}

        def read(page_url: str) -> dict[str, Any]:
            page_url = canonical_page_url(page_url)
            with claims_lock:
                page_lock = page_locks.setdefault(page_url, threading.Lock())
            with page_lock:
                with claims_lock:
                    source = sources.get(page_url)
                if source is None:
                    source = self._fetch_page(run_id, page_url, source_type_for(page_url, url))
                    with claims_lock:
                        sources[page_url] = source
            if source.text is None:
                return {"error": f"The page could not be read: {source.reason}", "url": page_url}
            return {"url": page_url, "source_type": source.source_type, "text": excerpt(source.text)}

        def record(fields: dict[str, Any]) -> int:
            source_url = canonical_page_url(str(fields.pop("source_url", None) or reading[0].url))
            with claims_lock:
                source = sources.get(source_url)
            if source is None or source.text is None:
                raise UnknownSource(NOT_READ)
            # The quote is the page's own sentences, never text the model retyped. Set on the caller's dict,
            # which the evaluator agent's task shows.
            numbers = fields.pop("sentences", None)
            try:
                fields["quote"] = quote_from(source.text, numbers)
            except NoSuchSentences as exc:
                raise ClaimRefused(str(exc)) from None
            fields = _as_shown(fields)
            # A per-month figure on a page's yearly view is billed yearly, whatever the model said.
            fields["billing"] = billing_on_page(fields, source.text, numbers)
            if competitor.name:  # the founder confirmed this name, so every claim lands in its column
                fields["company"] = competitor.name
            fields["competitor"] = name  # its step card and column on the live page (#41)
            with claims_lock, self.db.connect() as conn:
                kept = {cid: c for cid, c in claims.items() if cid not in failed}
                if feature_cap_reached(fields, kept.values()):
                    raise ClaimRefused(FEATURE_CAP)
                for cid, earlier in kept.items():
                    if claim_source[cid] is source and _repeats(fields, earlier):
                        raise ClaimRefused(f"Already recorded as claim {cid}: record each price once")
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
                    "nli_score = %s, value_in_quote = %s, value_text = %s, "
                    "amount = CASE WHEN %s THEN amount END "
                    "WHERE id = %s AND label IS NULL",
                    (
                        label,
                        reason,
                        support.get("quote_found"),
                        support.get("numbers_match"),
                        support.get("nli_score"),
                        support.get("value_in_quote"),
                        value,
                        value != UNKNOWN_VALUE,
                        claim_id,
                    ),
                ).rowcount
                if updated:  # the same transaction, so the matrix and the progress view agree
                    progress.labelled(conn, run_id, claim_id, label, reason)
            if updated:
                with claims_lock:
                    (failed if problem else supported).add(claim_id)
            return {"label": label, "reason": reason, **support}

        def run_agents(page_intro: str, page_text: str, agents_part: int) -> str | None:
            return find_and_check_claims(
                run_id=run_id,
                page_intro=page_intro,
                page_text=page_text,
                llm=self.llm,
                hermes_home=self.hermes_home,
                record=record,
                check=check,
                read=read,
                fallbacks=self.llm_fallbacks,
                on_switch=lambda switch: record_switches(self.db, run_id, (switch,)),
                on_hand=hand,
                budget=budget,
                part=agents_part,
                ask=lambda question: self._ask(run_id, budget, question),
                on_tool=steps,
            )

        official_failure = official.reason if first is not official else None
        with steps.step(progress.reading_caption(first.url), READ_SAVED_PAGE):
            failure = run_agents(intro, excerpt(first.text), part)

        def cross_check() -> set[int]:
            """The evaluator agent's cross-check. For each claim the rules pick, look for another source: one
            search, then each page read is a search round of the claim. A page that disagrees sends the claim
            back to the main agent, once. Returns the claims that ran out of search rounds."""
            capped: set[int] = set()
            if self.search is None:
                return capped
            with claims_lock, self.db.connect() as conn:
                evidence = self._evidence(conn, run_id, supported, [s.id for s in sources.values()])
                recorded = {cid: (claims[cid], claim_source[cid]) for cid in sorted(claims)}
                checked = set(supported)
            settled = settle(evidence, official_failure)
            sent = 0
            for claim_id, (claim, source) in recorded.items():
                need = cross_check_need(
                    supported=claim_id in checked,
                    kind=str(claim.get("kind", "")),
                    source_type=source.source_type,
                    page_date=source.page_date,
                    label=settled[claim_id].label,
                )
                if need is None or budget.limit_reached():
                    continue
                if budget.rounds_used(claim_id) >= budget.limits.max_rounds_per_claim:
                    capped.add(claim_id)
                    continue
                if budget.use_tool_call():
                    break
                words = (str(claim.get("company", "")), str(claim.get("plan", "")), "pricing")
                try:
                    found = self.search.search(" ".join(w for w in words if w))
                except SearchError as exc:
                    record_switches(self.db, run_id, exc.switches)
                    log.warning("cross-check search for claim %s failed: %s", claim_id, exc.reason)
                    continue
                record_switches(self.db, run_id, found.switches)
                for hit in found.hits:
                    hit_url = canonical_page_url(hit.url)
                    if hit_url == source.url or budget.limit_reached():
                        continue
                    if not budget.use_round(claim_id):
                        capped.add(claim_id)
                        break
                    if budget.use_tool_call():
                        break
                    with claims_lock:
                        page = sources.get(hit_url)
                    if page is None:
                        page = self._fetch_page(run_id, hit_url, source_type_for(hit_url, url))
                        with claims_lock:
                            sources[hit_url] = page
                    if page.text is None:
                        continue
                    if need == NEWER_SOURCE and not is_newer(page.page_date, source.page_date):
                        continue
                    verdict = evidence_from(claim, page.text)
                    if verdict is None:
                        continue
                    if verdict[0] != AGAINST:
                        break  # another source agrees: nothing more to look for
                    if not budget.send_back(claim_id):
                        continue  # refused: this claim was sent back already
                    with self.db.connect() as conn:
                        progress.sent_back(conn, run_id, claim_id, f"{host_of(page.url)} says: {verdict[1]}")
                    sent += 1
                    task = (
                        f"{SENT_BACK}: the {claim.get('plan')} {claim.get('kind')} of "
                        f"{claim.get('company')}. "
                        f'It was "{claim.get("value_text")}" on {source.url}, and this page disagrees. '
                        f"Record only what it says about the {claim.get('plan')} {claim.get('kind')}. "
                        f"Saved page from {page.url}"
                    )
                    reading[0] = page
                    try:
                        with steps.step(progress.reading_caption(page.url), READ_SAVED_PAGE):
                            run_agents(task, excerpt(page.text), (part + 1) * 1000 + sent)
                    finally:
                        reading[0] = first
            return capped

        capped = cross_check()
        stopped = budget.stopped_reason
        with claims_lock, self.db.connect() as conn:
            closed.append(stopped or NOT_CHECKED)
            # Every claim still without a label, including one whose check was cut off mid-way. A check that
            # lands later changes nothing: it only writes to claims with no label.
            unchecked = (
                conn.execute(
                    "UPDATE claims SET label = 'unknown', reason = %s "
                    "WHERE run_id = %s AND id = ANY(%s) AND label IS NULL RETURNING id",
                    (closed[0], run_id, list(claims)),
                ).fetchall()
                if claims
                else []
            )
            for claim_id in sorted(r["id"] for r in unchecked):
                progress.labelled(conn, run_id, claim_id, "unknown", closed[0])
            with conn.cursor() as cur:
                cur.executemany(
                    "UPDATE claims SET rounds_used = %s WHERE id = %s",
                    [(budget.rounds_used(claim_id), claim_id) for claim_id in claims],
                )
            company = competitor.name or _usual_company(claims.values()) or host_of(url)
            pages = list(sources.values())
            placed = self._prices_no_page_shows(conn, run_id, company, pages, name)
            # No claim came back: the price is still unknown, because the run stopped, every LLM failed, the
            # archived copy (the only page there was) gave nothing, or none was recorded from the page. A
            # confirmed competitor always shows in the results.
            if not claims and not placed:
                reason = stopped or (NO_LLM if failure else None)
                if reason is None and first is not official:
                    reason = official.reason
                self._unknown_price(conn, run_id, first.id, company, reason or NO_PRICE, name)
            self._settle(conn, run_id, supported, official_failure, [s.id for s in pages])
            self._round_cap_reached(conn, run_id, capped)
        return progress.DONE_CAPTION

    def _prices_no_page_shows(
        self,
        conn: Any,
        run_id: str,
        company: str,
        sources: list[_Source],
        competitor: str | None = None,
    ) -> bool:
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
                self._unknown_price(conn, run_id, source.id, company, reason, competitor)
                placed = True
        return placed

    def _settle(
        self,
        conn: Any,
        run_id: str,
        supported: set[int],
        official_failure: str | None,
        source_ids: list[int],
    ) -> None:
        """Apply the label rules that compare claims (`labels.settle`) to one competitor's claims (those
        from `source_ids`) and store what changed."""
        evidence = self._evidence(conn, run_id, supported, source_ids)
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

    def _round_cap_reached(self, conn: Any, run_id: str, claim_ids: set[int]) -> None:
        """A claim that needed another source but used all its search rounds stays unknown, and says so."""
        for claim_id in sorted(claim_ids):
            row = conn.execute(
                "UPDATE claims SET reason = %s || '; ' || lower(left(reason, 1)) || substr(reason, 2) "
                "WHERE id = %s AND label = 'unknown' AND reason IS NOT NULL AND reason <> '' "
                "RETURNING reason",
                (ROUND_CAP, claim_id),
            ).fetchone()
            if row:
                progress.labelled(conn, run_id, claim_id, "unknown", row["reason"])

    def _evidence(self, conn: Any, run_id: str, supported: set[int], source_ids: list[int]) -> list[Evidence]:
        """One competitor's claims (those from `source_ids`) as the label rules read them."""
        rows = conn.execute(
            """SELECT c.id, c.company, c.kind, c.plan, c.value_text, c.amount, c.currency, c.billing, c.unit,
                      c.inclusion, c.label, c.reason, s.source_type, s.url, s.page_date
               FROM claims c JOIN sources s ON s.id = c.source_id
               WHERE c.run_id = %s AND c.source_id = ANY(%s) ORDER BY c.id""",
            (run_id, source_ids),
        ).fetchall()
        return [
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
                inclusion=r["inclusion"],
            )
            for r in rows
        ]

    def _unknown_price(
        self,
        conn: Any,
        run_id: str,
        source_id: int,
        company: str,
        reason: str,
        competitor: str | None = None,
    ) -> None:
        claim = {
            "company": company,
            "kind": "price",
            "value_text": UNKNOWN_VALUE,
            "competitor": competitor,
        }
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
            """INSERT INTO claims (run_id, company, plan, kind, value_text, amount, currency,
                                   unit, billing, quote, source_id, label, reason, inclusion, competitor)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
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
                claim.get("inclusion"),
                claim.get("competitor"),
            ),
        ).fetchone()
        return row["id"]

    def history(self, *, session_id: str) -> list[dict[str, Any]]:
        """This visitor's runs, newest first: what the run history shows (#33). Never another visitor's."""
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT r.id, r.product_description, r.status, r.created_at, "
                "       COALESCE(p.outside_scope OR p.note = %s, false) AS outside_scope "
                "FROM runs r LEFT JOIN proposals p ON p.run_id = r.id "
                "WHERE r.session_id = %s ORDER BY r.created_at DESC, r.id",
                (OUTSIDE_SCOPE, session_id),
            ).fetchall()
        return [
            {
                "id": str(r["id"]),
                "product_description": r["product_description"],
                "status": r["status"],
                "outside_scope": r["outside_scope"],
                "created_at": r["created_at"].isoformat(),
            }
            for r in rows
        ]

    def get(self, *, session_id: str, run_id: str) -> dict[str, Any] | None:
        try:
            uuid.UUID(run_id)
        except ValueError:
            return None
        with self.db.connect() as conn:
            run = conn.execute(
                "SELECT id, status, product_description, error, created_at, finished_at, run_seconds, "
                "tool_calls, direction_questions, limit_reached FROM runs WHERE id = %s AND session_id = %s",
                (run_id, session_id),
            ).fetchone()
            if run is None:
                return None
            claims = conn.execute(
                """SELECT c.id, c.company, c.plan, c.kind, c.inclusion, c.value_text, c.amount,
                          c.currency, c.billing, c.unit, c.quote, c.label, c.reason, c.replaced_by_id,
                          c.founder_pick, c.founder_dismissed, c.quote_found, c.numbers_match, c.nli_score,
                          c.value_in_quote,
                          c.rounds_used, s.url AS source_url,
                          s.id AS source_id, s.source_type, s.access_state, s.read_at, s.page_date,
                          EXISTS (SELECT 1 FROM saved_pages p WHERE p.source_id = s.id) AS has_saved_page
                   FROM claims c JOIN sources s ON s.id = c.source_id
                   WHERE c.run_id = %s ORDER BY c.id""",
                (run_id,),
            ).fetchall()
            proposal = conn.execute(
                "SELECT product_tags, competitors, note, outside_scope, created_at AS proposed_at, "
                "search_expansion_status, search_expansion_error, search_expansion_count, "
                "search_expansion_added FROM proposals "
                "WHERE run_id = %s",
                (run_id,),
            ).fetchone()
            confirmed = conn.execute(
                "SELECT name, pricing_url, origin FROM run_competitors WHERE run_id = %s ORDER BY position",
                (run_id,),
            ).fetchall()
            questions = conn.execute(
                "SELECT id, kind, question, options, answer, changed_search, asked_by, other "
                "FROM direction_questions WHERE run_id = %s ORDER BY id",
                (run_id,),
            ).fetchall()
        proposal_candidates = list(proposal["competitors"] or []) if proposal else []
        available_candidates = [
            candidate
            for candidate in proposal_candidates
            if candidate.get("access_state") in (None, "readable")
        ]
        blocked_candidates = [
            candidate
            for candidate in proposal_candidates
            if candidate.get("access_state") not in (None, "readable")
        ]
        return {
            "id": str(run["id"]),
            "status": run["status"],
            "product_description": run["product_description"],
            "error": run["error"],
            "started_at": run["created_at"].isoformat(),  # the page's elapsed timer counts from here
            # When the run ended (None while it runs): the live page's summary counts to here (#41).
            "finished_at": run["finished_at"].isoformat() if run["finished_at"] else None,
            # What the run used of its limits; empty while it runs.
            "records": {
                "run_seconds": run["run_seconds"],
                "tool_calls": run["tool_calls"],
                "direction_questions": run["direction_questions"],  # the competitor question counts as one
                "limit_reached": run["limit_reached"],
            },
            # What the main agent proposed (None for a run started on a named pricing page), and the
            # competitors the founder confirmed. The proposal's `proposed_at` ends the page's "Finding
            # competitors" time.
            # `outside_scope`: the product is not an AI agent, so the page offers no competitor hunt.
            "proposal": (
                {
                    **proposal,
                    "competitors": available_candidates[:MAX_COMPETITORS],
                    "alternatives": available_candidates[MAX_COMPETITORS:],
                    "blocked_candidates": blocked_candidates,
                    "proposed_at": proposal["proposed_at"].isoformat(),
                    # Runs from before the column carry only the agent's note.
                    "outside_scope": proposal["outside_scope"] or proposal["note"] == OUTSIDE_SCOPE,
                }
                if proposal
                else None
            ),
            "competitors": [dict(c) for c in confirmed],
            "direction_questions": [dict(q) for q in questions],
            # The question an agent waits on right now, with the options to click (and "Other" to type).
            "pending_question": self._pending_question(questions),
            "claims": [_claim_out(c, i) for i, c in enumerate(claims, start=1)],
            "provider_switches": list_switches(self.db, run_id),
            # What the run used so far (#43): model calls and tokens, tool calls, outside services. Its
            # time is `started_at` to `finished_at`, as the page counts it.
            "usage": usage.read(self.db, run_id),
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
    if kind == "included":
        return as_included(fields)
    fields = {k: v for k, v in fields.items() if k != "inclusion"}
    if is_contact_sales(kind, value, quote):
        return {**fields, "value_text": "Contact sales", "amount": None, "currency": None}
    amount, currency = price_amount_and_currency(value)
    return {**fields, "amount": Decimal(amount) if amount else None, "currency": currency}


def _repeats(claim: dict[str, Any], earlier: dict[str, Any]) -> bool:
    """True when `claim` states what `earlier`, from the same page, already states: the same plan, kind,
    billing and inclusion, and the same amount in the same unit (a unit only one of them names does not tell
    them apart), or for a claim with no amount the same words."""

    def same(field: str) -> bool:
        def words(c: dict[str, Any]) -> str:
            return str(c.get(field) or "").casefold().strip()

        return words(claim) == words(earlier)

    if plan_key(claim) != plan_key(earlier) or not all(same(f) for f in ("kind", "billing", "inclusion")):
        return False
    units = {normal_unit(c.get("unit")) for c in (claim, earlier)}
    if len(units - {""}) > 1:
        return False
    if claim.get("amount") is not None or earlier.get("amount") is not None:
        return all(claim.get(f) == earlier.get(f) for f in ("amount", "currency"))
    return same("value_text")


def _confirmed(item: dict[str, Any], shown: list[dict[str, Any]]) -> Competitor:
    """One competitor the founder confirmed. It keeps its proposal's origin only when it
    is that proposal unchanged; anything else is the founder's own."""
    name, url = str(item["name"]).strip(), str(item["pricing_url"]).strip()
    for s in shown:
        if (s["name"], s["pricing_url"]) == (name, url):
            return Competitor(url, name, s["origin"])
    return Competitor(url, name)


def _usual_company(claims: Any) -> str | None:
    """The company most claims name, so a claim code adds lands in the same column."""
    names = Counter(str(c.get("company", "")) for c in claims if c.get("company"))
    return names.most_common(1)[0][0] if names else None


# Row columns that go into `support_check` or `source` rather than the claim's top level.
_NESTED = {
    *("quote_found", "numbers_match", "nli_score", "value_in_quote", "replaced_by_id", "amount"),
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
            "value_in_quote": row["value_in_quote"],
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
