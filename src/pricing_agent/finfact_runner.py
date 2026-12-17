"""Live text verifier for the reduced Fin-Fact evaluation."""

from __future__ import annotations

import re
from collections import Counter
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


# Variants tried on the separate 30-case tune manifest (2026-12-17); none was written from held-out cases.
RELAXED_PROMPT = """You verify one claim using only the supplied evidence sentences.
Never use outside knowledge.

1. Copy, word for word, up to three evidence sentences that together settle the claim.
2. Label the claim:
   - "true": the copied sentences confirm the claim.
   - "false": the copied sentences contradict the claim or show it is a hoax or fabrication.
   - "NEI": the evidence does not settle it: it is only background, confirms just part of the claim, calls it
     mixed or unproven, or would need a guess.

Return exactly one JSON object:
{"quotes": ["<copied sentence>", ...], "label": "true" | "false" | "NEI"}
Use an empty list for NEI."""

FACTCHECK_PROMPT = """You read excerpts from a fact-checking article (such as Snopes or PolitiFact) about one
claim, and give the article's verdict. Use only the excerpts; never use outside knowledge.

The claim may be a headline or a question. Judge what it asserts.
- "true": the excerpts show the claim is accurate (true or essentially true).
- "false": the excerpts show the claim is wrong, a hoax, a fabrication, a misattribution, or a satire taken as
  fact. Debunking language ("there is no evidence", "this is not true", "a hoax") means false.
- "NEI": the excerpts show the claim is a mixture of true and false, unproven, outdated, or they do not let
  you tell which. Background alone, or only reports that people shared the claim, is NEI.

1. Copy, word for word, up to three excerpt sentences that best show the verdict.
2. Give the label.

Return exactly one JSON object:
{"quotes": ["<copied sentence>", ...], "label": "true" | "false" | "NEI"}
Use an empty list for NEI."""

EXAMPLES = """

Examples (invented, for the format only):
Claim: A new law taxes every home sale at 3.8%.
Excerpts: - The 3.8% tax applies only to investment income above $250,000 for couples. - Most home sales are
not affected.
Answer: {"quotes": ["The 3.8% tax applies only to investment income above $250,000 for couples."],
"label": "false"}

Claim: The company reported record revenue in 2012.
Excerpts: - In its 2012 annual report, the company reported its highest revenue ever.
Answer: {"quotes": ["In its 2012 annual report, the company reported its highest revenue ever."],
"label": "true"}

Claim: Truckers will strike nationwide on 1 April.
Excerpts: - Messages about a strike circulated in 2005 and again in 2008. - Organizers said some drivers might
stay home, but no union called a strike.
Answer: {"quotes": ["Organizers said some drivers might stay home, but no union called a strike."],
"label": "NEI"}"""

PROMPTS = {
    "strict": SYSTEM_PROMPT,
    "relaxed": RELAXED_PROMPT,
    "factcheck": FACTCHECK_PROMPT,
    "factcheck-examples": FACTCHECK_PROMPT + EXAMPLES,
}
VARIANTS = tuple(PROMPTS)

_OVERLAP = 0.8


def _tokens(text: str) -> list[str]:
    return _plain(text).split()


def quote_matches(quote: str, sentences: list[str]) -> bool:
    """Loose match: most of a quote's words appear in one evidence sentence (models trim or retype)."""
    words = _tokens(quote)
    if len(" ".join(words)) < _MIN_QUOTE_CHARS:
        return False
    for sentence in sentences:
        have = set(_tokens(sentence))
        if sum(word in have for word in words) / len(words) >= _OVERLAP:
            return True
    return False


@dataclass(frozen=True)
class LLMFinFactVerifier:
    model: JSONModel
    variant: str = "strict"

    def verify(self, case: FinFactInput) -> FinFactDecision:
        evidence = "\n".join(f"- {item.sentence}" for item in case.evidence)
        raw = self.model.ask(PROMPTS[self.variant], f"Claim:\n{case.claim}\n\nEvidence:\n{evidence}")
        label = raw.get("label")
        if not isinstance(label, str):
            raise ValueError("Fin-Fact model reply must contain a string label")
        normalized = {"true": "true", "false": "false", "nei": "NEI"}.get(label.strip().casefold())
        if normalized is None:
            raise ValueError("Fin-Fact model label must be true, false or NEI")
        if normalized == "NEI":
            return FinFactDecision("NEI")
        if self.variant == "strict":
            quote = raw.get("quote")
            # A true/false answer stands only on a sentence that is really in the evidence; otherwise it is an
            # overclaim and becomes NEI.
            ok = isinstance(quote, str) and quote_in_evidence(quote, evidence)
        else:
            quotes = raw.get("quotes")
            sentences = [item.sentence for item in case.evidence]
            ok = isinstance(quotes, list) and any(
                isinstance(q, str) and quote_matches(q, sentences) for q in quotes[:3]
            )
        return FinFactDecision(normalized if ok else "NEI")


@dataclass(frozen=True)
class MajorityVerifier:
    """Ask the same single-call verifier several times (with sampling on) and keep the most common label.

    A tie, or no label reached by most samples, is NEI: when samples disagree, the evidence does not
    settle the claim clearly enough to state it as true or false.
    """

    inner: LLMFinFactVerifier
    samples: int = 3

    def verify(self, case: FinFactInput) -> FinFactDecision:
        votes = Counter(self.inner.verify(case).label for _ in range(self.samples))
        label, count = votes.most_common(1)[0]
        return FinFactDecision(label if count * 2 > self.samples else "NEI")
