"""The no-price rule (ADR 0002), enforced in code: the agent never names or suggests a price for the
founder's product. The prompt asks for this too, but only this module decides."""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from pricing_agent.currency import CURRENCIES, SYMBOLS, code_of
from pricing_agent.numbers import NUMBER, SIGNIFICANT, numbers_in, parse_number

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

# A money amount: a currency sign or code next to a number. The signs are `currency.SYMBOLS`, one map for
# reading pages and replies; every code the founder can read unit prices in counts too, since a follow-up
# shows the model prices in it (bug #38). Signs and codes made of letters ("RM", "CHF") count in capitals
# only, so "try 3 plans" is not money; USD, EUR and GBP in any case, as before.
_LETTERS = re.compile(r"[A-Za-z]")
_SIGN = "|".join(
    rf"\b(?-i:{re.escape(s)})" if _LETTERS.match(s) else re.escape(s)
    for s in sorted(SYMBOLS, key=len, reverse=True)
)
_CODE = rf"\b(?:USD|EUR|GBP|(?-i:{'|'.join(CURRENCIES)}))"
_WORDS = {"dollar": "USD", "dollars": "USD", "euro": "EUR", "euros": "EUR"}
_MONEY = re.compile(
    rf"(?P<cur_before>{_SIGN}|{_CODE})\s?(?P<before>{NUMBER})"
    rf"|(?P<after>{NUMBER})\s?(?P<cur_after>{_SIGN}|{_CODE}\b|\b(?:dollars?|euros?)\b)",
    re.IGNORECASE,
)


def asks_for_own_price(message: str) -> bool:
    return bool(_ASKS_FOR_A_PRICE.search(message))


def _amounts(text: str) -> set[tuple[str | None, Decimal]]:
    """Every money amount in the text with its currency code (None when the sign is unknown), the number
    read like every other number (`numbers.py`)."""
    found: set[tuple[str | None, Decimal]] = set()
    for money in _MONEY.finditer(text):
        if (amount := parse_number(money.group("before") or money.group("after"))) is not None:
            sign = money.group("cur_before") or money.group("cur_after")
            found.add((_WORDS.get(sign.lower()) or code_of(sign), amount))
    return found


def _rounded(value: Decimal) -> set[Decimal]:
    """The figure and the figure rounded to 2 to 6 significant digits, as a model may quote it."""
    if not value:
        return {value}
    return {
        value.quantize(Decimal(1).scaleb(value.adjusted() - digits + 1), ROUND_HALF_UP).normalize()
        for digits in range(2, SIGNIFICANT + 1)
    } | {value.normalize()}


def suggests_a_price(
    reply: str, evidence: Iterable[str], converted: tuple[str, Iterable[str]] | None = None
) -> bool:
    """True when the reply advises a price, or names an amount that no collected claim states (so it can
    only be the agent's own number). `converted` is the founder's currency and the figures code converted
    into it: one of them, even rounded, counts only when the reply names it in that currency (bug #38)."""
    if _ADVISES_A_PRICE.search(reply):
        return True
    known: set[Decimal] = set()
    for text in evidence:
        known |= numbers_in(text)
    in_target: set[Decimal] = set()
    target = None
    if converted:
        target, figures = converted
        for text in figures:
            for figure in numbers_in(text):
                in_target |= _rounded(figure)
    return any(
        amount not in known and not (currency == target and amount in in_target)
        for currency, amount in _amounts(reply)
    )


POINTER_TO_EVIDENCE = (
    "I don't suggest a price for your product: that decision is yours. "
    "The evidence matrix shows what each competitor charges; the citations lead to its sources."
)
"""The reply in place of a price: no number, only where the founder can look. The follow-up carries the
citation numbers separately."""
