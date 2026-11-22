"""The no-price rule (ADR 0002), enforced in code: the agent never names or suggests a price for the
founder's product. The prompt asks for this too, but only this module decides."""

from __future__ import annotations

import re
from collections.abc import Iterable

# The founder asks what to charge for their own product.
_ASKS_FOR_A_PRICE = re.compile(
    r"\b(?:"
    r"what|how much|which price|what price)\b[^?.!]*\b(?:should|could|would|do|can)\s+(?:i|we)\s+"
    r"(?:charge|price|ask|bill|set)"
    r"|\b(?:recommend|suggest|propose|give me|tell me)\b[^?.!]*\bprice\b"
    r"|\bprice\s+(?:for\s+)?(?:my|our)\b"
    r"|\b(?:my|our)\s+(?:product'?s?\s+)?price\b"
    r"|\bwhat\s+(?:should|would)\s+(?:my|our)\s+(?:price|pricing)\b",
    re.IGNORECASE,
)

# A reply that advises the founder on their own price, whatever the number.
_ADVISES_A_PRICE = re.compile(
    r"\b(?:you|we)\s+(?:should|could|might|can|ought to)\s+(?:charge|price|set|go|ask|bill)\b"
    r"|\bi(?:'d| would)?\s+(?:recommend|suggest|go (?:for|with))\b"
    r"|\b(?:go|start)\s+(?:with|at|for)\s+[$€£]"
    r"|\bconsider\s+(?:charging|pricing)\b"
    r"|\b(?:charge|price (?:it|your product)|set your price)\s+(?:at|around|about)\b"
    r"|\byour (?:price|pricing) (?:should|could)\b",
    re.IGNORECASE,
)

# A money amount: a currency sign or code next to a number.
_MONEY = re.compile(
    r"(?:[$€£¥]|\b(?:USD|EUR|GBP)\s?)\s?\d[\d,]*(?:\.\d+)?"
    r"|\d[\d,]*(?:\.\d+)?\s?(?:USD|EUR|GBP|dollars?|euros?)\b",
    re.IGNORECASE,
)
_DIGITS = re.compile(r"\d[\d,]*(?:\.\d+)?")


def asks_for_own_price(message: str) -> bool:
    return bool(_ASKS_FOR_A_PRICE.search(message))


def _amounts(text: str) -> set[float]:
    found: set[float] = set()
    for money in _MONEY.findall(text):
        for digits in _DIGITS.findall(money):
            try:
                found.add(float(digits.replace(",", "")))
            except ValueError:
                pass
    return found


def suggests_a_price(reply: str, evidence: Iterable[str]) -> bool:
    """True when the reply advises a price, or names an amount that no collected claim states (so it can
    only be the agent's own number)."""
    if _ADVISES_A_PRICE.search(reply):
        return True
    known: set[float] = set()
    for text in evidence:
        known |= _amounts(text)
        known |= {float(d.replace(",", "")) for d in _DIGITS.findall(text) if d.replace(",", "")}
    return not _amounts(reply) <= known


POINTER_TO_EVIDENCE = (
    "I don't suggest a price for your product: that decision is yours. "
    "The evidence matrix shows what each competitor charges; the citations lead to its sources."
)
"""The reply in place of a price: no number, only where the founder can look. The follow-up carries the
citation numbers separately."""
