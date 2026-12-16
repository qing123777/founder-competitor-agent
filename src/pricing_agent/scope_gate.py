"""Scope gate: one cheap model call, before any web search, that asks whether the founder's description is an
AI agent product (ADR 0010). Scout covers only those, so anything else ends the proposal with no search.

The call goes through the same pacing transport as the agents (`llm_pace.PacedTransport`), so it waits its
turn under the provider's per-minute limit and counts to the run's usage. It tries each link of the LLM chain
in order. When no link gives a clear yes or no, `check` returns None and the run goes on to the search: the
main agent's own `ai_agent` reading still applies there (fail open).
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass

import httpx

from pricing_agent.llm_pace import PacedTransport, _shared_inner  # pyright: ignore[reportPrivateUsage]
from pricing_agent.providers import LLMConfig

log = logging.getLogger(__name__)

MARKER = "Scope gate for Scout"
SYSTEM_PROMPT = (
    f"{MARKER}. Scout compares the prices of AI agent products: software in which an AI model does work on "
    "its own for its users (answers customers, books meetings, writes code, manages investments, ...). "
    "Read the founder's message and decide whether it is about such a product. Founders often write a "
    'request, such as "I\'m building an AI agent for X, help me find competitors": judge the product it '
    "names, not the wording, so that is in scope. Not in scope: a product that is not software, software "
    "with no AI doing the work, a question with no product in it, a recipe, or text with no meaning. When it "
    "plausibly is an AI agent product, it is in scope. Reply with one JSON object "
    'only, no other text: {"in_scope": true or false, "reason": "at most 12 words"}'
)
TIMEOUT_SECONDS = 30.0
ECHO_CHARS = 60
REASON_CHARS = 120  # the prompt asks for at most 12 words; a longer reply is cut
_WORD = re.compile(r"[^\W\d_]{2,}")  # two letters in a row, in any alphabet
_OBJECT = re.compile(r"\{[^{}]*\}")


@dataclass(frozen=True)
class Verdict:
    in_scope: bool
    reason: str


def outside_scope_note(description: str, reason: str = "") -> str:
    """What the founder reads when the gate stops the run: their own words back, short, and the model's reason
    on one capped line, so they can see why and fix the description."""
    words = " ".join(description.split())
    if len(words) > ECHO_CHARS:
        words = words[:ECHO_CHARS].rstrip() + "…"
    subject = f'"{words}"' if _WORD.search(words) else "Your description"
    why = " ".join(reason.split()).rstrip(".")
    if len(why) > REASON_CHARS:
        why = why[:REASON_CHARS].rstrip() + "…"
    return (
        f"Scout compares pricing for AI agent products. {subject} doesn't look like one, so no search was "
        f"run.{f' Why: {why}.' if why else ''} If an AI does the work in your product, say so in your "
        "description and start a new run."
    )


def parse_verdict(text: str) -> tuple[bool, str] | None:
    """The last JSON object in the reply with a true/false `in_scope` (a model may think aloud first)."""
    for raw in reversed(_OBJECT.findall(text)):
        try:
            found = json.loads(raw)
        except ValueError:
            continue
        if isinstance(found, dict) and isinstance(found.get("in_scope"), bool):
            return found["in_scope"], str(found.get("reason") or "")
    return None


def _ask(client: httpx.Client, link: LLMConfig, description: str) -> Verdict | None:
    response = client.post(
        f"{link.base_url.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {link.api_key}"},
        json={
            "model": link.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Product description:\n{description}"},
            ],
            "temperature": 0,
            "max_tokens": 1024,  # room for a reasoning model's thinking before the JSON
        },
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"].get("content") or ""
    parsed = parse_verdict(str(content))
    return Verdict(*parsed) if parsed else None


def check(description: str, llm: LLMConfig, fallbacks: Sequence[LLMConfig] = ()) -> Verdict | None:
    """Whether `description` is an AI agent product, or None when no model gave a clear answer. Text with no
    word in it is outside scope without asking a model."""
    if not _WORD.search(description):
        return Verdict(False, "no words in the description")
    with httpx.Client(transport=PacedTransport(_shared_inner(True)), timeout=TIMEOUT_SECONDS) as client:
        for link in (llm, *fallbacks):
            try:
                verdict = _ask(client, link, description)
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                log.warning("scope gate: %s could not answer: %s", link.name, type(exc).__name__)
                continue
            if verdict is not None:
                return verdict
            log.warning("scope gate: %s gave no clear yes or no", link.name)
    return None
