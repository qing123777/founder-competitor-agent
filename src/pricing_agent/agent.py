"""The two Hermes agents.

The main agent reads a saved page and records claims through a fixed form. Each recorded claim is handed at
once to the evaluator agent: a Hermes subagent (`delegate_task`) with its own context window, which runs the
support check through the `check_support` tool. Delegation runs in the background, so the main agent keeps
working while claims are checked; this needs the long-running app process (see `main.py`).
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any, cast

from pricing_agent.knowledge import SEARCH_TOOL_SCHEMA, search_tool
from pricing_agent.limits import TIME_LIMIT, RunBudget
from pricing_agent.llm_chain import LLMChain, SwitchSink
from pricing_agent.providers import LLMConfig

log = logging.getLogger(__name__)

TOOLSET = "pricing"

RECORD_CLAIM_SCHEMA: dict[str, Any] = {
    "name": "record_claim",
    "description": (
        "Record one fact found on the page: one price, or one thing a plan includes. "
        "Call it once per fact. `quote` must be copied word for word from the page."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "company": {"type": "string", "description": "Company name."},
            "plan": {"type": "string", "description": "Plan name, such as Pro. Empty if none."},
            "kind": {"type": "string", "enum": ["price", "included", "basic"]},
            "value_text": {"type": "string", "description": "The value as the page states it."},
            "quote": {"type": "string", "description": "Exact text from the page that states the value."},
            "amount": {"type": "number"},
            "currency": {"type": "string"},
            "unit": {
                "type": "string",
                "description": "What the price is charged per: seat, minute, credit...",
            },
            "billing": {"type": "string", "enum": ["monthly", "annual", "one-off"]},
            "source_url": {
                "type": "string",
                "description": "The page the quote is from, if not the first page you were given. "
                "Read it with read_page first.",
            },
        },
        "required": ["company", "kind", "value_text", "quote"],
    },
}

READ_PAGE_SCHEMA: dict[str, Any] = {
    "name": "read_page",
    "description": (
        "Open one more page about this competitor's prices, such as its FAQ, a review site, or an archived "
        "copy, and return its saved text. Record claims from it with its address as source_url."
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

SYSTEM_PROMPT = (
    "You extract pricing facts from one saved web page for a founder comparing competitors. "
    "Use only the page text you are given. For each price, and for each thing a plan includes, call "
    "record_claim once, with the exact quote from the page. Never guess a value that is not on the page: "
    "when the page says to contact sales, record that as the value. You may open other pages that state "
    "the competitor's prices with read_page. "
    "Never suggest a price for the founder's own product. Each claim you record is checked by the "
    "evaluator agent; you do not check claims yourself."
)


def evaluator_task(claim_id: int, claim: dict[str, Any]) -> dict[str, str]:
    """The evaluator agent's task. It sees only this, not the main agent's conversation."""
    return {
        "goal": (
            f"Support check for claim_id {claim_id}. Call check_support with claim_id {claim_id} once, "
            "then reply with the label and reason it returns, in one line. Do not change the result."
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


class UnknownSource(ValueError):
    """A claim names a page the run has not read."""


class _Run:
    def __init__(
        self,
        agent: Any,
        record: RecordClaim,
        check: CheckClaim,
        read: ReadPage,
        budget: RunBudget,
        hand: HandClaim,
    ) -> None:
        self.agent = agent
        self.record = record
        self.check = check
        self.read = read
        self.budget = budget
        self.hand = hand


def _refused(reason: str) -> str:
    return json.dumps({"error": f"{reason}: the run has stopped. Do not call any more tools."})


_runs: dict[str, _Run] = {}  # main agent's session id -> its run, while the main agent works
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
    except UnknownSource as exc:
        return json.dumps({"error": str(exc)})
    if reason := _spawn_evaluator(run, claim_id, claim):
        return _refused(reason)  # stored but never checked, so it ends unknown with the reason
    return json.dumps({"ok": True, "claim_id": claim_id, "status": "handed to the evaluator agent"})


def _spawn_evaluator(run: _Run, claim_id: int, claim: dict[str, Any]) -> str | None:
    """Start the evaluator agent on one claim, in the background. A claim it never checks ends unknown.

    The spawn counts as one tool call of the run (spec #1: the counter counts each `spawn`, `steer` and
    `continue`). Code only ever spawns: the agents' models never see `delegate_task`, since their toolset is
    `pricing` alone, so no `steer` or `continue` happens. Returns why the spawn was refused, or None."""
    from tools.delegate_tool import delegate_task

    if reason := run.budget.use_tool_call():
        return reason
    with _lock:
        _pending[claim_id] = run
    run.hand(claim_id)  # before the spawn, so it comes before the evaluator agent's check
    with _spawn_lock:
        result = delegate_task(
            tasks=[evaluator_task(claim_id, claim)], background=True, parent_agent=run.agent
        )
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


def _read_page(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    """Open one more page, counted as one tool call of the main agent's run. Only the main agent reads
    pages; an evaluator agent checks the page its claim came from."""
    with _lock:
        run = _runs.get(session_id or "")
    if run is None:
        return json.dumps({"error": "Only the main agent of a run reads pages."})
    if reason := run.budget.use_tool_call():
        return _refused(reason)
    url = str(args.get("url") or "")
    if not url.startswith(("http://", "https://")):
        return json.dumps({"error": "url must be a full web address."})
    return json.dumps(run.read(url), ensure_ascii=False)


def _search_knowledge_base(args: dict[str, Any], session_id: str | None = None, **kwargs: Any) -> str:
    """The knowledge base search, counted as one tool call of the main agent's run. An evaluator agent's
    session is not tied to a run Hermes lets us look up, so its calls are refused without being counted
    (bounded by Hermes' own per-agent budget); its task never needs the knowledge base."""
    with _lock:
        run = _runs.get(session_id or "")
    if run is None:
        return json.dumps({"error": "Only the main agent of a run searches the knowledge base."})
    if reason := run.budget.use_tool_call():
        return _refused(reason)
    return search_tool(args, **kwargs)


def _ensure_hermes(hermes_home: str) -> None:
    """Hermes reads its home folder at import time, so set it before the first import."""
    global _registered
    if _registered:
        return
    os.environ.setdefault("HERMES_HOME", hermes_home)
    os.environ.setdefault("HERMES_DISABLE_PLUGINS", "1")
    os.makedirs(os.environ["HERMES_HOME"], exist_ok=True)
    import tools.delegate_tool  # noqa: F401  (registers delegate_task)
    from tools.registry import registry

    registry.register(name="record_claim", toolset=TOOLSET, schema=RECORD_CLAIM_SCHEMA, handler=_record_claim)
    registry.register(name="read_page", toolset=TOOLSET, schema=READ_PAGE_SCHEMA, handler=_read_page)
    registry.register(
        name="check_support", toolset=TOOLSET, schema=CHECK_SUPPORT_SCHEMA, handler=_check_support
    )
    # Read only: the knowledge base's own connection refuses writes.
    registry.register(
        name="search_knowledge_base",
        toolset=TOOLSET,
        schema=SEARCH_TOOL_SCHEMA,
        handler=_search_knowledge_base,
    )
    _registered = True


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
    on_hand: HandClaim = lambda claim_id: None,
) -> str | None:
    """Run the main agent on one saved page. Each claim it records goes to `record` straight away and then to
    the evaluator agent, which calls `check`. Returns once every evaluator agent has finished, or when the
    run reaches a limit in `budget`; claims left without a label are the caller's to settle.

    Hermes moves down `fallbacks` in order when a provider errors or runs out of quota; each switch of the
    main agent goes to `on_switch`. Evaluator agents inherit the same chain (Hermes gives an unpinned
    delegated child its parent's fallback chain), but their switches are not recorded. Returns None, or why
    every LLM provider failed (for the server log, not for visitors)."""
    _ensure_hermes(hermes_home)
    from run_agent import AIAgent

    session = f"run-{run_id}"
    chain = LLMChain(llm, fallbacks, on_switch)
    agent = AIAgent(
        # Typed as one dict, but Hermes takes an ordered list too (agent_init_fallback.py).
        fallback_model=cast(Any, chain.hermes_fallbacks()),
        status_callback=chain.on_status,
        base_url=llm.base_url,
        api_key=llm.api_key,
        provider="custom",
        model=llm.model,
        enabled_toolsets=[TOOLSET],
        quiet_mode=True,
        skip_memory=True,
        skip_context_files=True,
        skip_background_review=True,
        max_iterations=20,
        session_id=session,
        ephemeral_system_prompt=SYSTEM_PROMPT,
    )
    run = _Run(agent, record, check, read, budget, on_hand)
    budget.on_stop(lambda: _stop_agents(agent, session, budget.stopped_reason or TIME_LIMIT))
    # Interrupts the agents at the deadline, so a main agent waiting on its model stops then, not later.
    deadline = threading.Timer(budget.remaining(), budget.stop, args=(TIME_LIMIT,))
    deadline.daemon = True
    deadline.start()
    with _lock:
        _runs[session] = run

    results: list[dict[str, Any]] = []
    crashed: list[BaseException] = []

    def converse() -> None:
        try:
            results.append(agent.run_conversation(f"{page_intro}:\n\n{page_text}"))
        except BaseException as exc:  # raised again on the run's thread below
            crashed.append(exc)

    # On its own thread, so the run ends at its time limit even if an interrupt does not stop the agent.
    main = threading.Thread(target=converse, daemon=True)
    main.start()
    while main.is_alive() and not budget.limit_reached():
        main.join(timeout=0.1)
    try:
        with _lock:
            _runs.pop(session, None)
        if crashed and not budget.limit_reached():
            raise crashed[0]
        _wait_for_evaluators(session, budget)
    finally:
        deadline.cancel()
        with _lock:
            for cid in [cid for cid, owner in _pending.items() if owner is run]:
                _pending.pop(cid)
    return chain.failure(results[0]) if results else None
