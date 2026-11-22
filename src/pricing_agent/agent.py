"""The main agent: a Hermes AIAgent that reads a saved page and records claims through a fixed form."""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable, Sequence
from typing import Any, cast

from pricing_agent.llm_chain import LLMChain, SwitchSink
from pricing_agent.providers import LLMConfig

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
        },
        "required": ["company", "kind", "value_text", "quote"],
    },
}

SYSTEM_PROMPT = (
    "You extract pricing facts from one saved web page for a founder comparing competitors. "
    "Use only the page text you are given. For each price, and for each thing a plan includes, call "
    "record_claim once, with the exact quote from the page. Never guess a value that is not on the page. "
    "Never suggest a price for the founder's own product."
)


ClaimSink = Callable[[dict[str, Any]], None]
"""Called once per recorded claim, at once, so the claim is stored while the agent is still working."""

_sinks: dict[str, ClaimSink] = {}
_lock = threading.Lock()
_registered = False


def _record_claim(args: dict[str, Any], session_id: str | None = None, **_: Any) -> str:
    with _lock:
        sink = _sinks.get(session_id or "")
    if sink is None:
        return json.dumps({"error": "No run is collecting claims for this session."})
    sink(dict(args))
    return json.dumps({"ok": True})


def _ensure_hermes(hermes_home: str) -> None:
    """Hermes reads its home folder at import time, so set it before the first import."""
    global _registered
    if _registered:
        return
    os.environ.setdefault("HERMES_HOME", hermes_home)
    os.environ.setdefault("HERMES_DISABLE_PLUGINS", "1")
    os.makedirs(os.environ["HERMES_HOME"], exist_ok=True)
    from tools.registry import registry

    registry.register(name="record_claim", toolset=TOOLSET, schema=RECORD_CLAIM_SCHEMA, handler=_record_claim)
    _registered = True


def extract_claims(
    *,
    run_id: str,
    page_url: str,
    page_text: str,
    llm: LLMConfig,
    hermes_home: str,
    on_claim: ClaimSink,
    fallbacks: Sequence[LLMConfig] = (),
    on_switch: SwitchSink | None = None,
) -> str | None:
    """Run the main agent on one saved page; each claim it records goes to `on_claim` straight away.

    Hermes moves down `fallbacks` in order when a provider errors or runs out of quota; each switch goes
    to `on_switch`. Returns None, or why every provider failed (for the server log, not for visitors)."""
    _ensure_hermes(hermes_home)
    from run_agent import AIAgent

    session = f"run-{run_id}"
    chain = LLMChain(llm, fallbacks, on_switch)
    with _lock:
        _sinks[session] = on_claim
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
            max_iterations=20,
            session_id=session,
            ephemeral_system_prompt=SYSTEM_PROMPT,
        )
        result = agent.run_conversation(f"Saved page from {page_url}:\n\n{page_text}")
        return chain.failure(result)
    finally:
        with _lock:
            _sinks.pop(session, None)
