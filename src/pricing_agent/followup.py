"""The main agent's reply to a founder's follow-up message after a run.

The model only picks what kind of message it is, through one of three tools: answer from the evidence
already collected, start a new search, or off-topic. Code then builds the reply and applies the no-price
rule (`no_price.py`), so nothing the model writes reaches the founder unchecked.
"""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, cast

from pricing_agent import usage
from pricing_agent.currency import converted_figure
from pricing_agent.llm_chain import LLMChain, SwitchSink
from pricing_agent.providers import LLMConfig
from pricing_agent.unit_prices import known_prices

TOOLSET = "followup"

ANSWER_SCHEMA: dict[str, Any] = {
    "name": "answer_from_evidence",
    "description": (
        "Answer the founder's question using only the claims listed in the message. "
        "Cite the citation numbers you used."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "answer": {"type": "string", "description": "A short answer, at most three sentences."},
            "citations": {"type": "array", "items": {"type": "integer"}},
        },
        "required": ["answer", "citations"],
    },
}

NEW_SEARCH_SCHEMA: dict[str, Any] = {
    "name": "start_new_search",
    "description": (
        "The question needs facts the claims do not hold, such as another competitor. "
        "Give that competitor's pricing page web address."
    ),
    "parameters": {
        "type": "object",
        "properties": {"competitor_url": {"type": "string", "description": "An https:// web address."}},
        "required": ["competitor_url"],
    },
}

OFF_TOPIC_SCHEMA: dict[str, Any] = {
    "name": "off_topic",
    "description": "The message is not about competitor pricing or this run's evidence.",
    "parameters": {"type": "object", "properties": {}},
}

SYSTEM_PROMPT = (
    "You help a founder read the evidence collected about competitors' pricing. Call exactly one tool: "
    "answer_from_evidence when the listed claims answer the question, start_new_search when it needs new "
    "facts such as another competitor, or off_topic when it is about something else. Use only the listed "
    "claims. Never name or suggest a price for the founder's own product, and give no positioning advice."
)


@dataclass
class Choice:
    """What the model picked. `tool` is None when it replied without calling a tool."""

    tool: str | None = None
    args: dict[str, Any] = field(default_factory=dict)


_choices: dict[str, Choice] = {}  # agent session id -> what it picked
_lock = threading.Lock()
_registered = False


def _handler(name: str) -> Any:
    def handle(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
        with _lock:
            choice = _choices.get(session_id or "")
            if choice is None:
                return json.dumps({"error": "No follow-up is waiting for this session."})
            if choice.tool is not None:
                return json.dumps({"error": "Only one tool may be called per follow-up."})
            choice.tool, choice.args = name, dict(args)
        return json.dumps({"ok": True})

    return handle


def _ensure_tools(hermes_home: str) -> None:
    global _registered
    from pricing_agent.agent import _ensure_hermes  # pyright: ignore[reportPrivateUsage]

    _ensure_hermes(hermes_home)
    if _registered:
        return
    from tools.registry import registry

    for schema in (ANSWER_SCHEMA, NEW_SEARCH_SCHEMA, OFF_TOPIC_SCHEMA):
        name = schema["name"]
        registry.register(
            name=name, toolset=TOOLSET, schema=schema, handler=usage.counted_tool(name, _handler(name))
        )
    _registered = True


def evidence_prompt(
    product_description: str,
    claims: list[dict[str, Any]],
    history: list[dict[str, Any]],
    message: str,
    unit_price_groups: list[dict[str, Any]],
) -> str:
    """The follow-up's context: the run's claims, and the unit prices code worked out from them (converted
    into the founder's currency when chosen), so the model quotes those rather than dividing on its own."""
    lines = [f"Founder's product: {product_description}", "", "Claims collected in this run:"]
    for c in claims:
        reason = f" ({c['reason']})" if c.get("reason") else ""
        lines.append(
            f"[{c['citation']}] {c['company']} {c.get('plan') or ''} {c['kind']}: {c['value_text']} "
            f'- label {c.get("label") or "not checked"}{reason}; quote: "{c.get("quote", "")}"'
        )
    worked_out = known_prices(unit_price_groups)
    if worked_out:
        lines += ["", "Unit prices worked out by code from these claims (quote them as they are):"]
        for unit, p in worked_out:
            cites = "".join(f"[{c}]" for c in p["citations"])
            figure = converted_figure(p)  # shown in the founder's currency (#38)
            converted = f"; in {p['currency']}: {figure} per {unit}" if figure else ""
            lines.append(f"{cites} {p['company']} {p['plan'] or ''} per {unit}: {p['working']}{converted}")
    if history:
        lines += ["", "Earlier follow-ups:"]
        for h in history[-5:]:
            lines.append(f"Founder: {h['question']}\nYou: {h['answer']}")
    lines += ["", f"Founder's follow-up: {message}"]
    return "\n".join(lines)


def choose(
    *,
    llm: LLMConfig,
    hermes_home: str,
    prompt: str,
    fallbacks: Sequence[LLMConfig] = (),
    on_switch: SwitchSink | None = None,
) -> tuple[Choice, str]:
    """Ask the main agent's model which kind of follow-up this is. Returns its choice and its final text.
    Hermes moves down `fallbacks` like a run does; each switch is logged and goes to `on_switch`."""
    _ensure_tools(hermes_home)
    from run_agent import AIAgent

    session = f"followup-{uuid.uuid4()}"
    choice = Choice()
    with _lock:
        _choices[session] = choice
    chain = LLMChain(llm, fallbacks, on_switch)
    try:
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
            max_iterations=3,
            session_id=session,
            ephemeral_system_prompt=SYSTEM_PROMPT,
        )
        result = agent.run_conversation(prompt)
    finally:
        with _lock:
            _choices.pop(session, None)
    if isinstance(result, dict):
        chain.failure(result)  # every provider failed: logged and recorded as a switch to "none left"
    text = result.get("final_response") if isinstance(result, dict) else None
    return choice, str(text or "")
