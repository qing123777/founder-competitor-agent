"""The two Hermes agents.

The main agent reads a saved page and records claims through a fixed form. Each recorded claim is handed at
once to the evaluator agent: a Hermes subagent (`delegate_task`) with its own context window, which runs the
support check through the `check_support` tool. Delegation runs in the background, so the main agent keeps
working while claims are checked; this needs the long-running app process (see `main.py`).
"""

from __future__ import annotations

import contextvars
import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, cast

from pricing_agent import llm_pace, usage
from pricing_agent.includes import INCLUSIONS, MAX_FEATURES
from pricing_agent.knowledge import SEARCH_TOOL_SCHEMA, search_tool
from pricing_agent.limits import TIME_LIMIT, RunBudget
from pricing_agent.llm_chain import LLMChain, SwitchSink
from pricing_agent.proposal import PROPOSE_TOOL_SCHEMA
from pricing_agent.providers import LLMConfig
from pricing_agent.search import SearchError

log = logging.getLogger(__name__)

TOOLSET = "pricing"  # the price search: read_page, ask_founder
CLAIM_TOOLSET = "claims"  # record_claim: all a page reader is given
EVALUATOR_TOOLSET = "evaluator"  # check_support, relay_question: all an evaluator agent is given
KNOWLEDGE_TOOLSET = "knowledge"  # search_knowledge_base, for the price search and the proposal
PROPOSAL_TOOLSET = "proposal"  # search_web, propose_competitors
# Read-only tools that Hermes may run several at a time when the model calls them in one turn. Hermes runs
# only the tools in its own `_PARALLEL_SAFE_TOOLS` set in parallel, so `_ensure_hermes` adds these to it.
# `read_page` is safe because the run saves each page once under a per-address lock (runs.py) and the run
# budget counts under its own lock.
PARALLEL_SAFE = frozenset({"search_knowledge_base", "search_web", "read_page"})
HERMES_MAX_CHILDREN = 100

RECORD_CLAIM_SCHEMA: dict[str, Any] = {
    "name": "record_claim",
    "description": (
        "Record one fact found on the page: one price, or one thing a plan includes. "
        "Call it once per fact. Name the numbered sentences of the page that state it; code copies them "
        "as the quote."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "company": {"type": "string", "description": "Company name."},
            "plan": {"type": "string", "description": "Plan name, such as Pro. Empty if none."},
            "kind": {
                "type": "string",
                "enum": ["price", "included", "basic"],
                "description": "An add-on or overage price (extra credits, extra seats) is kind price with "
                "its unit, never kind included.",
            },
            "value_text": {
                "type": "string",
                "description": "The value as the page states it, in only the page's words.",
            },
            "sentences": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "The numbers of the page's sentences that state the value, as shown in "
                "[brackets]: one, or a few next to each other, such as [12, 13].",
            },
            "amount": {"type": "number"},
            "currency": {"type": "string"},
            "unit": {
                "type": "string",
                "description": "What the price is charged per: seat, minute, credit...",
            },
            "billing": {"type": "string", "enum": ["monthly", "annual", "one-off"]},
            "inclusion": {
                "type": "string",
                "enum": list(INCLUSIONS),
                "description": "For kind included: usage included in a paid plan, a free plan's or trial's "
                "free quota, a seat limit (each with its number and unit), or a key feature with no number "
                "(one line of text).",
            },
            "source_url": {
                "type": "string",
                "description": "The page the quote is from, if not the first page you were given. "
                "Read it with read_page first.",
            },
        },
        "required": ["company", "kind", "value_text", "sentences"],
    },
}

READ_PAGE_SCHEMA: dict[str, Any] = {
    "name": "read_page",
    "description": (
        "Open one more page about this competitor's prices, such as its FAQ, a review site, or an archived "
        "copy. A page reader reads it and records its claims for you; you get back what it recorded and a "
        "note on what to look for next, not the page text."
    ),
    "parameters": {
        "type": "object",
        "properties": {"url": {"type": "string", "description": "The page's full web address."}},
        "required": ["url"],
    },
}

CHECK_SUPPORT_SCHEMA: dict[str, Any] = {
    "name": "check_support",
    "description": (
        "Evaluator agent only. Run the support check on one claim: code confirms its quote is on the saved "
        "page, then an NLI model confirms the quote supports the claim. Returns the label and reason."
    ),
    "parameters": {
        "type": "object",
        "properties": {"claim_id": {"type": "integer", "description": "The claim to check."}},
        "required": ["claim_id"],
    },
}

ASK_FOUNDER_SCHEMA: dict[str, Any] = {
    "name": "ask_founder",
    "description": (
        "Ask the founder one direction question, only when the answer changes what you search for next. "
        "Give 2 to 4 options; the founder can also type another answer. At most 3 per run, the competitor "
        "list counted: when code refuses, decide yourself. Returns the founder's answer."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "One short question for the founder."},
            "options": {"type": "array", "items": {"type": "string"}, "description": "2 to 4 choices."},
            "default_option": {
                "type": "string",
                "description": "The option you would take without asking. Never shown to the founder.",
            },
        },
        "required": ["question", "options"],
    },
}

RELAY_QUESTION_SCHEMA: dict[str, Any] = {
    "name": "relay_question",
    "description": (
        "Evaluator agent only. When a claim can be read in several ways and the answer changes what the main "
        "agent should search for, pass one question to the founder, in this fixed form. Code shows it to the "
        "founder word for word and returns the answer. At most 3 questions per run; skip it when unsure."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "claim_id": {"type": "integer", "description": "The claim the question is about."},
            "question": {"type": "string"},
            "options": {"type": "array", "items": {"type": "string"}, "description": "2 to 4 choices."},
            "default_option": {"type": "string", "description": "The option you would go on with."},
        },
        "required": ["claim_id", "question", "options"],
    },
}

_EXTRACTING = (
    "You extract pricing facts from one saved web page for a founder comparing competitors. "
    "Use only the page text you are given: each of its sentences is on its own line, numbered like [3]. "
    "For each price, and for each thing a plan includes, call record_claim once, with the numbers of the "
    "sentences that state it; never retype them. What a plan includes: each number (usage "
    "included in a paid plan, a free quota, a seat limit) with its amount and unit, and at most "
    f"{MAX_FEATURES} key features per plan, one line each, picking those closest to the founder's product. "
    "Never guess a value that is not on the page: when the page says to contact sales, record that as the "
    "value. "
)
_NOT_YOURS = (
    "Never suggest a price for the founder's own product. Each claim you record is checked by the "
    "evaluator agent; you do not check claims yourself."
)

SYSTEM_PROMPT = (
    _EXTRACTING
    + "You may open other pages that state the competitor's prices with read_page, which records their "
    "claims for you: never record them again. The knowledge "
    "base (search_knowledge_base) holds known companies' pricing and About page addresses, what each does "
    "and its pricing unit, never prices: read it to find pages worth opening. Several read_page or "
    "search_knowledge_base calls in one turn run at the same time. "
    "Ask the founder a direction question with ask_founder only when the answer changes what you search "
    "for next, such as which of several products they mean; never to ask for a price. " + _NOT_YOURS
)

# A page reader's prompt: the main agent's rules for one page, without the tools a reader is not given.
READER_PROMPT = _EXTRACTING + _NOT_YOURS

PROPOSAL_TASK = "Propose competitors for this product."
PROPOSAL_PROMPT = (
    "Before any price search, you propose the founder's closest competitors. First read the knowledge base "
    "of AI agent companies with search_knowledge_base, then use search_web to find competitors it lacks. "
    "Several calls in one turn run at the same time. Then call propose_competitors once: the product's tags "
    "(what it does, customer type, pricing unit), reusing the knowledge base's own words whenever one "
    "describes the product, otherwise your own plain words (never force a product into a near value), "
    "and up to 10 candidates that do what the product does: a knowledge base company by its id, a company "
    "found by web search with its site. When the knowledge base has no company like the product, search "
    "the web for them. "
    "Never invent a company. Never suggest a price for the founder's product. Code ranks the candidates by "
    "shared tags, and the founder confirms or edits the list. "
    "Set ai_agent false only when the product is clearly not an AI agent product (no AI model does work "
    "for its users); when in doubt, true. With false, skip the searches and propose no candidates."
)

SEARCH_WEB_SCHEMA: dict[str, Any] = {
    "name": "search_web",
    "description": (
        "Search the web for companies that compete with the founder's product. Returns titles, addresses "
        "and snippets. Read only."
    ),
    "parameters": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "What to search for."}},
        "required": ["query"],
    },
}


def evaluator_task(claim_id: int, claim: dict[str, Any]) -> dict[str, str]:
    """The evaluator agent's task. It sees only this, not the main agent's conversation."""
    return {
        "goal": (
            f"Support check for claim_id {claim_id}. Call check_support with claim_id {claim_id} once, "
            "then reply with the label and reason it returns, in one line. Do not change the result. "
            "Only if the claim can be read in several ways and the answer changes what should be searched "
            f"next, call relay_question with claim_id {claim_id} first; otherwise do not."
        ),
        "context": "The claim, as the main agent recorded it:\n" + json.dumps(claim, ensure_ascii=False),
    }


RecordClaim = Callable[[dict[str, Any]], int]
"""Stores one recorded claim, not yet checked, and returns its id."""
CheckClaim = Callable[[int], dict[str, Any]]
"""Runs the support check on one claim, stores the result, and returns it for the evaluator agent."""
ReadPage = Callable[[str], dict[str, Any]]
"""Fetches and saves one more page for the run, and returns its text or why it could not be read."""
HandClaim = Callable[[int], None]
"""Notes that a claim is being handed to the evaluator agent, for the live progress view."""


@dataclass(frozen=True)
class Question:
    """A direction question for the founder, from the main agent or relayed from an evaluator agent."""

    asked_by: str  # "main agent" or "evaluator agent"
    question: str
    options: tuple[str, ...]
    default_option: str | None = None
    claim_id: int | None = None


AskFounder = Callable[[Question], dict[str, Any]]
"""Shows the question to the founder, waits for the answer, and returns what the agent is told: the
`answer` and whether it was typed (`other`), or an `error`."""

NO_QUESTIONS = "The founder cannot be asked here."


def _no_questions(question: Question) -> dict[str, Any]:
    return {"error": NO_QUESTIONS}


WebSearch = Callable[[str], list[dict[str, str]]]
"""Searches the web for one query and returns its hits (title, url, snippet); raises SearchError."""
Propose = Callable[[dict[str, Any]], int]
"""Ranks and stores the main agent's proposal, and returns how many competitors the founder is shown."""


class ToolSink(Protocol):
    """Hears each tool call of an agent: `started(call_id, name, args)` as it starts, `done(call_id, name,
    args, result)` as it ends (Hermes' `tool_start_callback` and `tool_complete_callback`)."""

    def started(self, call_id: str | None, name: str, args: dict[str, Any] | None, /) -> None: ...

    def done(self, call_id: str | None, name: str, args: dict[str, Any] | None, result: Any, /) -> None: ...


class ClaimRefused(ValueError):
    """A claim the run does not store; the message tells the main agent why."""


class UnknownSource(ClaimRefused):
    """A claim names a page the run has not read."""


class _Proposal:
    """The main agent proposing competitors: its budget, its web search and where the proposal goes."""

    def __init__(self, budget: RunBudget, search: WebSearch, propose: Propose) -> None:
        self.budget = budget
        self.search = search
        self.propose = propose
        self.done = False


class _Run:
    """One conversation of a run: the main agent's, or a page reader's (`reader_of` is then the main one)."""

    def __init__(
        self,
        agent: Any,
        record: RecordClaim,
        check: CheckClaim,
        read: ReadPage,
        budget: RunBudget,
        hand: HandClaim,
        ask: AskFounder,
        session: str = "",
        new_agent: Callable[[str], Any] | None = None,
        reader_of: _Run | None = None,
    ) -> None:
        self.agent = agent
        self.record = record
        self.check = check
        self.read = read
        self.budget = budget
        self.hand = hand
        self.ask = ask
        self.session = session
        self.new_agent = new_agent  # builds a page reader's agent for a session id
        self.reader_of = reader_of
        self.readers: list[_Run] = []  # the page readers this main agent started

    def with_readers(self) -> tuple[_Run, ...]:
        """This conversation and its page readers' conversations, whose evaluator agents the run waits for."""
        return (self, *self.readers)


def _refused(reason: str) -> str:
    return json.dumps({"error": f"{reason}: the run has stopped. Do not call any more tools."})


_runs: dict[str, _Run] = {}  # main agent's session id -> its run, while the main agent works
_proposals: dict[str, _Proposal] = {}  # main agent's session id -> its proposal, while it proposes
# claim id -> its run, until the evaluator agent runs the claim's support check
_pending: dict[int, _Run] = {}
_lock = threading.Lock()
# Hermes builds child agents on the calling thread, and building them is not thread-safe.
_spawn_lock = threading.Lock()
_registered = False


def _record_claim(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    with _lock:
        run = _runs.get(session_id or "")
    if run is None:
        return json.dumps({"error": "No run is collecting claims for this session."})
    if reason := run.budget.use_tool_call():
        return _refused(reason)
    claim = dict(args)
    try:
        claim_id = run.record(claim)
    except ClaimRefused as exc:
        return json.dumps({"error": str(exc)})
    if reason := _spawn_evaluator(run, claim_id, claim):
        return _refused(reason)  # stored but never checked, so it ends unknown with the reason
    return json.dumps({"ok": True, "claim_id": claim_id, "status": "handed to the evaluator agent"})


def _spawn_evaluator(run: _Run, claim_id: int, claim: dict[str, Any]) -> str | None:
    """Start the evaluator agent on one claim, in the background. A claim it never checks ends unknown.

    The spawn counts as one tool call of the run. Code only ever spawns: the agents' models never see
    `delegate_task`, since their toolset is `pricing` alone, so no `steer` or `continue` happens (which is
    why send-backs are counted per claim in code, `RunBudget.send_back`). Returns why the spawn was refused,
    or None."""
    from tools.async_delegation import active_count
    from tools.delegate_tool import delegate_task

    if reason := run.budget.use_tool_call():
        return reason
    with _lock:
        _pending[claim_id] = run
    run.hand(claim_id)  # before the spawn, so it comes before the evaluator agent's check
    with _spawn_lock:
        # At most `max_evaluators` evaluator agents at once, across every run: they share the model
        # provider's per-minute limit. The main agent waits here for a free place.
        while active_count() >= llm_pace.current().max_evaluators:
            if reason := run.budget.limit_reached():
                with _lock:
                    _pending.pop(claim_id, None)
                return reason  # the claim ends unknown with this reason
            time.sleep(0.05)
        result = delegate_task(
            tasks=[evaluator_task(claim_id, claim)], background=True, parent_agent=run.agent
        )
    usage.count_tool("delegate_task")  # code spawning the evaluator agent, not a model's tool call
    try:
        status = json.loads(result).get("status")
    except ValueError:
        status = None
    if status != "dispatched":
        log.warning("evaluator agent for claim %s was not dispatched in the background: %s", claim_id, result)
    return None


def _check_support(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    with _lock:
        main_run = _runs.get(session_id or "")
    if main_run is not None:
        if reason := main_run.budget.use_tool_call():
            return _refused(reason)
        return json.dumps({"error": "Only the evaluator agent runs the support check."})
    try:
        claim_id = int(args.get("claim_id"))  # pyright: ignore[reportArgumentType]
    except (TypeError, ValueError):
        return json.dumps({"error": "claim_id must be a number."})
    with _lock:
        run = _pending.get(claim_id)
    if run is None:
        return json.dumps({"error": f"Claim {claim_id} is not waiting for a support check."})
    if reason := run.budget.use_tool_call():
        return _refused(reason)  # the claim stays unchecked, so it ends unknown with the reason
    with _lock:
        if _pending.pop(claim_id, None) is None:
            return json.dumps({"error": f"Claim {claim_id} is not waiting for a support check."})
    return json.dumps(run.check(claim_id))


def _untagged(option: str) -> str:
    """An option without a trailing "(Recommended)" tag: every option is equal."""
    return re.sub(r"\s*\((?:recommended)\)\s*$", "", option.strip(), flags=re.IGNORECASE).strip()


def _question_from(asked_by: str, args: dict[str, Any], claim_id: int | None = None) -> Question | str:
    """The question as the agent gave it, or why it is refused. Wording is kept as it is."""
    text = str(args.get("question") or "").strip()
    raw = args.get("options")
    options = [_untagged(str(o)) for o in raw] if isinstance(raw, list) else []
    options = [o for o in options if o]
    if not text:
        return "question must not be empty."
    if not 2 <= len(options) <= 4 or len(set(options)) != len(options):
        return "Give 2 to 4 different options (the founder can type another answer)."
    default = _untagged(str(args.get("default_option") or "")) or None
    return Question(asked_by, text, tuple(options), default if default in options else None, claim_id)


def _ask_founder(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    with _lock:
        run = _runs.get(session_id or "")
    if run is None:
        return json.dumps(
            {"error": "Only the main agent asks the founder; an evaluator uses relay_question."}
        )
    if reason := run.budget.use_tool_call():
        return _refused(reason)
    question = _question_from("main agent", args)
    if isinstance(question, str):
        return json.dumps({"error": question})
    return json.dumps(run.ask(question), ensure_ascii=False)


def _relay_question(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    with _lock:
        main_run = _runs.get(session_id or "")
    if main_run is not None:
        return json.dumps({"error": "Only the evaluator agent relays questions; ask with ask_founder."})
    try:
        claim_id = int(args.get("claim_id"))  # pyright: ignore[reportArgumentType]
    except (TypeError, ValueError):
        return json.dumps({"error": "claim_id must be a number."})
    with _lock:
        run = _pending.get(claim_id)
    if run is None:
        return json.dumps({"error": f"Claim {claim_id} is not waiting for a support check."})
    if reason := run.budget.use_tool_call():
        return _refused(reason)
    question = _question_from("evaluator agent", args, claim_id)
    if isinstance(question, str):
        return json.dumps({"error": question})
    return json.dumps(run.ask(question), ensure_ascii=False)


READER_MAX_ITERATIONS = 8  # one page: its record_claim batches and a closing note
READER_NOTE_CHARS = 500  # the note rides in every later main-agent request, so it stays short

READ_PAGE_TASK = (
    "Read this one page for the main agent: record each price on it, and what each plan includes, with "
    "record_claim (this page is already the claims' source). Then reply in one line: what the main agent "
    "should still look for, and the address of any page named here that states more prices."
)


def _read_page(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    """Open one more page, counted as one tool call of the main agent's run. Only the main agent reads
    pages; an evaluator agent checks the page its claim came from.

    A page reader reads it: a fresh, short conversation that sees only this page and records its claims.
    The main agent gets back what was recorded, never the page text, because every page in its own
    conversation was sent again with each later request: on a free model's tokens-per-minute limit that made
    a run slow, then too large to send (HTTP 413, #37)."""
    with _lock:
        run = _runs.get(session_id or "")
    if run is None or run.reader_of is not None:
        return json.dumps({"error": "Only the main agent of a run reads pages."})
    if reason := run.budget.use_tool_call():
        return _refused(reason)
    url = str(args.get("url") or "")
    if not url.startswith(("http://", "https://")):
        return json.dumps({"error": "url must be a full web address."})
    page = run.read(url)
    if "text" not in page or run.new_agent is None:
        return json.dumps(page, ensure_ascii=False)
    return json.dumps(_read_with_a_reader(run, run.new_agent, url, page), ensure_ascii=False)


def _read_with_a_reader(
    run: _Run, new_agent: Callable[[str], Any], url: str, page: dict[str, Any]
) -> dict[str, Any]:
    recorded: list[dict[str, Any]] = []

    def record(fields: dict[str, Any]) -> int:
        fields.setdefault("source_url", url)
        shown = {k: fields[k] for k in ("plan", "kind", "inclusion", "value_text") if fields.get(k)}
        claim_id = run.record(fields)
        recorded.append({"claim_id": claim_id, **shown})
        return claim_id

    with _lock:
        session = f"{run.session}-page-{len(run.readers) + 1}"
        reader = _Run(
            None, record, run.check, run.read, run.budget, run.hand, run.ask, session=session, reader_of=run
        )
        run.readers.append(reader)
    with _spawn_lock:  # Hermes' agent building is not thread-safe, and read_page may run in parallel
        reader.agent = new_agent(session)
    with _lock:
        _runs[session] = reader
    message = f"{READ_PAGE_TASK}\n\nSaved page from {url}:\n\n{page['text']}"
    try:
        results = _converse(reader.agent, session, message, run.budget)
        note = str((results[0] if results else {}).get("final_response") or "").strip()
        if not results:
            note = "The run's time limit came before the page reader finished."
    except Exception as exc:  # the page stays saved; the main agent may go on without it
        log.warning("page reader for %s failed: %s", url, exc)
        note = "The page was saved, but no model could read it."
    finally:
        with _lock:
            _runs.pop(session, None)
    return {
        "url": url,
        "source_type": page.get("source_type"),
        "read_by": "a page reader, which recorded these claims from it: do not record them again",
        "claims_recorded": recorded,
        "reader_note": note[:READER_NOTE_CHARS],
    }


def _search_knowledge_base(args: dict[str, Any], session_id: str | None = None, **kwargs: Any) -> str:
    """The knowledge base search, counted as one tool call of the main agent's run. An evaluator agent's
    session is not tied to a run Hermes lets us look up, so its calls are refused without being counted
    (bounded by Hermes' own per-agent budget); its task never needs the knowledge base."""
    with _lock:
        owner = _runs.get(session_id or "") or _proposals.get(session_id or "")
    if owner is None:
        return json.dumps({"error": "Only the main agent of a run searches the knowledge base."})
    if reason := owner.budget.use_tool_call():
        return _refused(reason)
    return search_tool(args, **kwargs)


def _search_web(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    """Web search while proposing competitors, one tool call each. Hits only point to companies: the sites
    they return are the only ones a candidate not in the knowledge base may come from."""
    with _lock:
        proposal = _proposals.get(session_id or "")
    if proposal is None:
        return json.dumps({"error": "Only the main agent proposing competitors searches the web."})
    if reason := proposal.budget.use_tool_call():
        return _refused(reason)
    query = str(args.get("query") or "").strip()
    if not query:
        return json.dumps({"error": "query must not be empty."})
    try:
        hits = proposal.search(query)
    except SearchError as exc:
        return json.dumps({"error": exc.reason})
    return json.dumps({"results": hits}, ensure_ascii=False)


def _propose_competitors(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    with _lock:
        proposal = _proposals.get(session_id or "")
    if proposal is None:
        return json.dumps({"error": "Only the main agent proposing competitors proposes them."})
    if reason := proposal.budget.use_tool_call():
        return _refused(reason)
    with _lock:
        if proposal.done:
            return json.dumps({"error": "The competitors are already proposed. End your turn."})
        proposal.done = True
    shown = proposal.propose(dict(args))
    return json.dumps({"ok": True, "shown_to_founder": shown, "next": "End your turn."})


def _ensure_hermes(hermes_home: str) -> None:
    """Hermes reads its home folder at import time, so set it before the first import."""
    global _registered
    if _registered:
        return
    os.environ.setdefault("HERMES_HOME", hermes_home)
    os.environ.setdefault("HERMES_DISABLE_PLUGINS", "1")
    os.makedirs(os.environ["HERMES_HOME"], exist_ok=True)
    # Hermes otherwise hides tools it does not know behind tool_search / tool_call, where the model must
    # pass each call as a JSON string; a free model got that wrong on the first real run. This home is ours.
    # Hermes refuses a background delegation beyond its own cap (10); ours (`LLMPace.max_evaluators`) is the
    # one that counts, so Hermes' is set out of its way.
    # Hermes asks an unknown model for `reasoning_effort: medium`; Groq's gpt-oss-120b answers HTTP 400 to
    # that, so every agent wasted one request before Hermes retried without it. Marking our models (all
    # under the "custom" provider) as not taking a reasoning level keeps the field off every request.
    with open(os.path.join(os.environ["HERMES_HOME"], "config.yaml"), "w", encoding="utf-8") as f:
        f.write(
            'tools:\n  tool_search:\n    enabled: "off"\n'
            f"delegation:\n  max_concurrent_children: {HERMES_MAX_CHILDREN}\n"
            "model_overrides:\n  custom:\n    _default:\n      supports_reasoning: false\n"
        )
    import agent.process_bootstrap as bootstrap
    import agent.tool_dispatch_helpers as dispatch
    import tools.delegate_tool  # noqa: F401  (registers delegate_task)
    from tools.registry import registry

    # Rebinding the module attribute is enough: Hermes reads the set only inside that module.
    dispatch._PARALLEL_SAFE_TOOLS = frozenset(dispatch._PARALLEL_SAFE_TOOLS | PARALLEL_SAFE)  # pyright: ignore[reportPrivateUsage]
    # Every model client Hermes builds (main agent, evaluator agents, fallbacks) imports this builder when it
    # builds one, so rebinding it paces them all (llm_pace.py).
    builder = bootstrap.build_keepalive_http_client
    bootstrap.build_keepalive_http_client = llm_pace.paced_client_builder(builder)
    _trim_hermes_prompts()

    def register(name: str, toolset: str, schema: dict[str, Any], handler: Callable[..., str]) -> None:
        # Each call is counted to the run's usage (#43).
        registry.register(
            name=name, toolset=toolset, schema=schema, handler=usage.counted_tool(name, handler)
        )

    register("record_claim", CLAIM_TOOLSET, RECORD_CLAIM_SCHEMA, _record_claim)
    register("read_page", TOOLSET, READ_PAGE_SCHEMA, _read_page)
    register("ask_founder", TOOLSET, ASK_FOUNDER_SCHEMA, _ask_founder)
    register("relay_question", EVALUATOR_TOOLSET, RELAY_QUESTION_SCHEMA, _relay_question)
    register("check_support", EVALUATOR_TOOLSET, CHECK_SUPPORT_SCHEMA, _check_support)
    # Read only: the knowledge base's own connection refuses writes.
    register("search_knowledge_base", KNOWLEDGE_TOOLSET, SEARCH_TOOL_SCHEMA, _search_knowledge_base)
    register("search_web", PROPOSAL_TOOLSET, SEARCH_WEB_SCHEMA, _search_web)
    register("propose_competitors", PROPOSAL_TOOLSET, PROPOSE_TOOL_SCHEMA, _propose_competitors)
    _registered = True


def _trim_hermes_prompts() -> None:
    """Keep each agent's system prompt to our own prompt. A free model allows few tokens a minute and every
    request resends the system prompt, which Hermes filled with about 2k tokens of its own: its identity,
    mid-turn steering, runtime notes, coding advice. Only its note on batching tool calls is kept, since our
    agents batch `record_claim` and `read_page`. Our prompt is the `ephemeral_system_prompt`, which Hermes
    adds on top of this at request time.

    An evaluator agent's prompt (Hermes' child prompt) also loaded the project files of the process' working
    directory (this repo's CLAUDE.md, about 1.2k tokens): it is now built without a workspace, and with the
    evaluator tools only."""
    import tools.delegate_tool as delegate
    from agent.prompt_builder import PARALLEL_TOOL_CALL_GUIDANCE
    from run_agent import AIAgent

    AIAgent._build_system_prompt = lambda self, system_message=None: PARALLEL_TOOL_CALL_GUIDANCE  # pyright: ignore[reportAttributeAccessIssue]
    child_prompt = delegate._build_child_system_prompt  # pyright: ignore[reportPrivateUsage]

    def without_workspace(**kwargs: Any) -> str:
        return child_prompt(**{**kwargs, "workspace_path": None})

    delegate._build_child_system_prompt = without_workspace  # pyright: ignore[reportPrivateUsage]

    # Hermes gives a child agent all of its parent's toolsets (there is no per-task choice), so a price
    # search's evaluator agent got record_claim, read_page and the rest too: ~860 tokens it never used.
    # Every agent that records claims (the main agent, a page reader) spawns evaluator agents, which get the
    # evaluator tools only. The parent is not given those tools itself: Hermes would intersect with them.
    child_toolsets = delegate._resolve_child_toolsets  # pyright: ignore[reportPrivateUsage]

    def evaluator_tools_only(parent_agent: Any, toolsets: Any, *args: Any, **kwargs: Any) -> Any:
        if CLAIM_TOOLSET in (getattr(parent_agent, "enabled_toolsets", None) or ()):
            _, disabled = child_toolsets(parent_agent, toolsets, *args, **kwargs)
            return [EVALUATOR_TOOLSET], disabled
        return child_toolsets(parent_agent, toolsets, *args, **kwargs)

    delegate._resolve_child_toolsets = evaluator_tools_only  # pyright: ignore[reportPrivateUsage]


def _wait_for_evaluators(session: str, budget: RunBudget) -> None:
    from tools.async_delegation import has_live_for_session

    while has_live_for_session(parent_session_id=session) and not budget.limit_reached():
        time.sleep(0.1)


def _stop_agents(agent: Any, session: str, reason: str) -> None:
    """Interrupt the main agent and its evaluator agents. Their late tool calls are refused anyway."""
    from tools.async_delegation import interrupt_for_session

    try:
        agent.interrupt(reason)
        interrupt_for_session(parent_session_id=session, reason=reason)
    except Exception:  # stopping must never fail the run, which returns what it has
        log.exception("could not interrupt the agents of %s", session)


def _main_agent(
    llm: LLMConfig,
    chain: LLMChain,
    session: str,
    prompt: str,
    toolsets: list[str],
    max_iterations: int,
    on_tool: ToolSink | None = None,
) -> Any:
    from run_agent import AIAgent

    return AIAgent(
        # Hermes calls these with (call id, tool name, arguments) as each tool call starts, and the same plus
        # the result as it ends.
        tool_start_callback=on_tool.started if on_tool else None,
        tool_complete_callback=on_tool.done if on_tool else None,
        # Typed as one dict, but Hermes takes an ordered list too (agent_init_fallback.py).
        fallback_model=cast(Any, chain.hermes_fallbacks()),
        status_callback=chain.on_status,
        base_url=llm.base_url,
        api_key=llm.api_key,
        provider="custom",
        model=llm.model,
        enabled_toolsets=toolsets,
        quiet_mode=True,
        skip_memory=True,
        skip_context_files=True,
        skip_background_review=True,
        max_iterations=max_iterations,
        session_id=session,
        ephemeral_system_prompt=prompt,
    )


def _converse(agent: Any, session: str, message: str, budget: RunBudget) -> list[dict[str, Any]]:
    """Run the main agent's turn on its own thread, so the run ends at its time limit even if an interrupt
    does not stop the agent. Returns its result (empty if it was cut off); raises what it raised."""
    budget.on_stop(lambda: _stop_agents(agent, session, budget.stopped_reason or TIME_LIMIT))
    # Interrupts the agents at the deadline, so a main agent waiting on its model stops then, not later.
    # The founder's waiting time is not the run's, so the deadline moves: this only checks it when it comes.
    deadline = threading.Timer(budget.remaining(), budget.limit_reached)
    deadline.daemon = True
    deadline.start()
    results: list[dict[str, Any]] = []
    crashed: list[BaseException] = []

    def converse() -> None:
        try:
            results.append(agent.run_conversation(message))
        except BaseException as exc:  # raised again on the run's thread below
            crashed.append(exc)

    # With the caller's context, so the run's usage counter (`usage.counting`) reaches the agent's requests.
    main = threading.Thread(target=contextvars.copy_context().run, args=(converse,), daemon=True)
    main.start()
    try:
        while main.is_alive() and not budget.limit_reached():
            main.join(timeout=0.1)
    finally:
        deadline.cancel()
    if crashed and not budget.limit_reached():
        raise crashed[0]
    return results


def find_and_check_claims(
    *,
    run_id: str,
    page_intro: str,
    page_text: str,
    llm: LLMConfig,
    hermes_home: str,
    record: RecordClaim,
    check: CheckClaim,
    read: ReadPage,
    budget: RunBudget,
    fallbacks: Sequence[LLMConfig] = (),
    on_switch: SwitchSink | None = None,
    part: int = 0,
    on_hand: HandClaim = lambda claim_id: None,
    ask: AskFounder = _no_questions,
    on_tool: ToolSink | None = None,
) -> str | None:
    """Run the main agent on one saved page. Each claim it records goes to `record` straight away and then to
    the evaluator agent, which calls `check`. Returns once every evaluator agent has finished, or when the
    run reaches a limit in `budget`; claims left without a label are the caller's to settle. `part` numbers
    the competitor within the run, so each competitor's main agent has its own session.

    Hermes moves down `fallbacks` in order when a provider errors or runs out of quota; each switch of the
    main agent goes to `on_switch`. Evaluator agents inherit the same chain (Hermes gives an unpinned
    delegated child its parent's fallback chain), but their switches are not recorded. Returns None, or why
    every LLM provider failed (for the server log, not for visitors). Each tool call of the main agent (not
    of its page readers, whose claims show as found) goes to `on_tool`, for the founder's live progress."""
    _ensure_hermes(hermes_home)
    session = f"run-{run_id}" if part == 0 else f"run-{run_id}-{part}"
    chain = LLMChain(llm, fallbacks, on_switch)
    toolsets = [TOOLSET, CLAIM_TOOLSET, KNOWLEDGE_TOOLSET]
    agent = _main_agent(llm, chain, session, SYSTEM_PROMPT, toolsets, 20, on_tool)

    def new_reader(reader_session: str) -> Any:
        """A page reader's agent: the same model chain, record_claim only, and fewer turns than the main
        agent's 20, since it reads one page."""
        reader_chain = LLMChain(llm, fallbacks, on_switch)
        return _main_agent(
            llm, reader_chain, reader_session, READER_PROMPT, [CLAIM_TOOLSET], READER_MAX_ITERATIONS
        )

    run = _Run(agent, record, check, read, budget, on_hand, ask, session=session, new_agent=new_reader)
    with _lock:
        _runs[session] = run
    try:
        try:
            results = _converse(agent, session, f"{page_intro}:\n\n{page_text}", budget)
        finally:
            with _lock:
                _runs.pop(session, None)
        for conversation in run.with_readers():
            _wait_for_evaluators(conversation.session, budget)
    finally:
        with _lock:
            conversations = run.with_readers()
            for cid in [cid for cid, owner in _pending.items() if owner in conversations]:
                _pending.pop(cid)
    return chain.failure(results[0]) if results else None


def find_competitors(
    *,
    run_id: str,
    product_description: str,
    tag_values: Sequence[tuple[str, str]],
    llm: LLMConfig,
    hermes_home: str,
    search: WebSearch,
    propose: Propose,
    budget: RunBudget,
    fallbacks: Sequence[LLMConfig] = (),
    on_switch: SwitchSink | None = None,
    on_tool: ToolSink | None = None,
    task: str = PROPOSAL_TASK,
    session_kind: str = "proposal",
) -> str | None:
    """Run the main agent on the founder's description, before any price search. It reads the knowledge
    base, searches the web through `search`, and hands its candidates to `propose` once. `tag_values` are
    the knowledge base's tags, so the product's tags can match them. Each tool call's start and end go to
    `on_tool`, for the founder's live progress. Returns None, or why every LLM provider failed (for the
    server log)."""
    _ensure_hermes(hermes_home)
    session = f"{session_kind}-{run_id}"
    chain = LLMChain(llm, fallbacks, on_switch)
    agent = _main_agent(
        llm, chain, session, PROPOSAL_PROMPT, [PROPOSAL_TOOLSET, KNOWLEDGE_TOOLSET], 12, on_tool
    )
    kinds = dict.fromkeys(k for k, _ in tag_values)
    vocabulary = "\n".join(f"- {kind}: " + ", ".join(v for k, v in tag_values if k == kind) for kind in kinds)
    message = (
        f"{task}\n\nThe founder's description of their product and customers:\n"
        f"{product_description}\n\nTag values in the knowledge base (reuse one, word for word, whenever it "
        f'describes the product: a company matches only on the same "does" value):\n'
        f"{vocabulary or '- none yet'}"
    )
    with _lock:
        _proposals[session] = _Proposal(budget, search, propose)
    try:
        results = _converse(agent, session, message, budget)
    finally:
        with _lock:
            _proposals.pop(session, None)
    return chain.failure(results[0]) if results else None
