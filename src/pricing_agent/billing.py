"""Whether a per-month price on a pricing page is billed monthly or yearly, read by code from the page.

Many pricing pages open on a Monthly / Yearly switch set to yearly. The saved page then shows "$18 per month"
with "Billed yearly, $216/year" on the next line, and the monthly price ($20) sits on the other view. A model
reading "$18 per month" calls it billed monthly. Code looks at the price's own sentences and the next two:
a "billed yearly" line whose total is about 12 times the price, or that names no total, makes it yearly.
A "billed monthly" line, another price, or a yearly total that is not 12 months of this price (a separate
yearly offer: "$20 per month, or $200 billed annually") leaves the model's billing as it is."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from pricing_agent.pages import amount_and_currency, sentences, shows_a_price

LOOK_AHEAD = 2  # sentences after the price that can say how it is billed: the plan card's next line or two
TOLERANCE = Decimal("0.05")  # pages round the monthly figure: $390 a year is shown as "$33 /mo." (2% off)

_YEARLY = re.compile(r"\b(?:billed|paid|charged)\s+(?:yearly|annually|annual|once a year|every year)\b", re.I)
_MONTHLY = re.compile(r"\b(?:billed|paid|charged)\s+(?:monthly|every month)\b|\bmonth[- ]to[- ]month\b", re.I)
_PER_MONTH = re.compile(r"\bmonth|/\s*mo\b|\bmo\.|\bmonthly\b", re.I)
_PER_YEAR = re.compile(r"\byear|/\s*yr\b|\bannual", re.I)


def billing_on_page(claim: dict[str, Any], text: str, numbers: object) -> str | None:
    """The claim's billing, corrected to "annual" when the page shows its per-month figure as billed yearly.
    Only a price stated per month with monthly or no billing can change; anything else returns as it came."""
    billing = claim.get("billing")
    if claim.get("kind") != "price" or billing not in (None, "monthly") or not _per_month(claim):
        return billing
    picked = _sentence_numbers(numbers)
    spans = sentences(text)
    if not picked or not 1 <= picked[0] <= picked[-1] <= len(spans):
        return billing
    price = _amount(str(claim.get("value_text") or ""))
    quote = text[spans[picked[0] - 1][0] : spans[picked[-1] - 1][1]]
    if _MONTHLY.search(quote):  # also when it names both: "$49 billed monthly, or $39 billed annually"
        return billing
    if _YEARLY.search(quote):
        return "annual"
    for a, b in spans[picked[-1] : picked[-1] + LOOK_AHEAD]:
        line = text[a:b]
        if _MONTHLY.search(line):
            return billing
        if _YEARLY.search(line):
            total = _amount(line) if shows_a_price(line) else None
            return "annual" if total is None or _twelve_months_of(price, total) else billing
        if shows_a_price(line):  # the next plan's price: its billing line is not this one's
            return billing
    return billing


def _per_month(claim: dict[str, Any]) -> bool:
    words = f"{claim.get('unit') or ''} {claim.get('value_text') or ''}"
    words = _YEARLY.sub(" ", _MONTHLY.sub(" ", words))  # "billed annually" says how, not what the figure is
    return bool(_PER_MONTH.search(words)) and not _PER_YEAR.search(words)


def _sentence_numbers(numbers: object) -> list[int]:
    if isinstance(numbers, int) and not isinstance(numbers, bool):
        numbers = [numbers]
    if not isinstance(numbers, list) or not all(
        isinstance(n, int) and not isinstance(n, bool) for n in numbers
    ):
        return []
    return sorted(set(numbers))


def _amount(words: str) -> Decimal | None:
    amount, _ = amount_and_currency(words)
    try:
        return Decimal(amount) if amount else None
    except InvalidOperation:
        return None


def _twelve_months_of(price: Decimal | None, total: Decimal) -> bool:
    if price is None or price <= 0:
        return False
    year = price * 12
    return abs(total - year) <= year * TOLERANCE
