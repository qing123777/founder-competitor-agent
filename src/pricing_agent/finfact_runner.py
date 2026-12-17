"""Live text verifier for the reduced Fin-Fact evaluation."""

from __future__ import annotations

import re
from dataclasses import dataclass

from pricing_agent.benchmark_llm import JSONModel
from pricing_agent.finfact_evaluation import FinFactDecision, FinFactInput

# Designed on the 22-case development manifest only (2026-12-17): the overclaims there were true/false answers
# drawn from background sentences, partial matches, or evidence that reported someone else making the claim.
# Requiring the one sentence that decides the claim, and checking that it is really in the evidence, turns
# those into NEI. The held-out manifest is scored with this prompt and was not read while writing it.
SYSTEM_PROMPT = """You verify one claim using only the supplied evidence sentences.
Never use outside knowledge.

Decide in two steps.
1. Find the single evidence sentence that settles the claim: it states the claim as fact, or it states that
   the claim is wrong. Copy that sentence word for word.
2. Label the claim:
   - "true": the copied sentence directly confirms the whole claim.
   - "false": the copied sentence directly contradicts the claim.
   - "NEI": no single sentence settles it. Use NEI when the evidence is only background, only reports that
     someone said or shared the claim, confirms just part of it, calls it mixed, unproven or unclear, or needs
     a guess to connect it to the claim.
When unsure between true or false and NEI, answer NEI.

Return exactly one JSON object:
{"quote": "<the copied sentence, or empty for NEI>", "label": "true" | "false" | "NEI"}"""

_MIN_QUOTE_CHARS = 20


def _plain(text: str) -> str:
    return re.sub(r"\W+", " ", text).casefold().strip()


def quote_in_evidence(quote: str, evidence: str) -> bool:
    """A quote counts only if a stretch of it long enough to mean something appears in the evidence."""
    plain = _plain(quote)
    return len(plain) >= _MIN_QUOTE_CHARS and plain in _plain(evidence)


@dataclass(frozen=True)
class LLMFinFactVerifier:
    model: JSONModel

    def verify(self, case: FinFactInput) -> FinFactDecision:
        evidence = "\n".join(f"- {item.sentence}" for item in case.evidence)
        raw = self.model.ask(SYSTEM_PROMPT, f"Claim:\n{case.claim}\n\nEvidence:\n{evidence}")
        label = raw.get("label")
        if not isinstance(label, str):
            raise ValueError("Fin-Fact model reply must contain a string label")
        normalized = {"true": "true", "false": "false", "nei": "NEI"}.get(label.strip().casefold())
        if normalized is None:
            raise ValueError("Fin-Fact model label must be true, false or NEI")
        quote = raw.get("quote")
        # A true/false answer stands only on a sentence that is really in the evidence; otherwise it is an
        # overclaim and becomes NEI.
        if normalized != "NEI" and not (isinstance(quote, str) and quote_in_evidence(quote, evidence)):
            return FinFactDecision("NEI")
        return FinFactDecision(normalized)
