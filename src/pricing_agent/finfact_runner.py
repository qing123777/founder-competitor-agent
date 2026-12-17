"""Live text verifier for the reduced Fin-Fact evaluation."""

from __future__ import annotations

from dataclasses import dataclass

from pricing_agent.benchmark_llm import JSONModel
from pricing_agent.finfact_evaluation import FinFactDecision, FinFactInput

SYSTEM_PROMPT = """You verify one financial claim using only the supplied evidence.
Return exactly one JSON object: {"label":"true"}, {"label":"false"}, or {"label":"NEI"}.
Use true only when the evidence supports the claim, false only when it contradicts the claim, and NEI when
the evidence is insufficient or ambiguous. Never use outside knowledge."""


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
        return FinFactDecision(normalized)
