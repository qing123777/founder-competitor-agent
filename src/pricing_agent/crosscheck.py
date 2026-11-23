"""The evaluator agent's cross-check rules: when to look for another source, and what another page says.

Code decides, never a model. A claim is cross-checked only when its own source leaves room for doubt:

| Claim | Cross-check |
|---|---|
| Not supported (no quote, quote does not support it) | None: it is unknown already |
| Only the company says it (`basic`) | None: company-claimed |
| Official page, quote supports it | None: the page was read in this run, so it is fresh |
| Sources conflict | Look for another source |
| Third-party only, or the official page would not open (an archived copy) | Look for another source |
| Third-party source with an old or missing date | Look for a newer source |
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from pricing_agent.numbers import numbers_in

ANOTHER_SOURCE = "another source"
NEWER_SOURCE = "newer source"

SUPPORTS = "supports"
AGAINST = "against"

# Decided 2026-11-23, not measured yet: tune it on the golden set (#15).
OLD_AFTER = timedelta(days=365)

_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


_MONEY = re.compile(r"[$€£¥₹]|\b(?:usd|eur|gbp|jpy|inr|cad|aud|chf)\b", re.IGNORECASE)
_PER_YEAR = re.compile(r"\b(?:annual|annually|yearly|per year|/ ?year|/ ?yr)\b", re.IGNORECASE)
_PER_MONTH = re.compile(r"\b(?:monthly|per month|/ ?month|/ ?mo)\b", re.IGNORECASE)


def _other_billing(claim: dict[str, Any], sentence: str) -> bool:
    """The sentence prices the other billing period (annual against monthly), so it is no disagreement."""
    billing = str(claim.get("billing") or "").casefold()
    if billing == "monthly":
        return bool(_PER_YEAR.search(sentence)) and not _PER_MONTH.search(sentence)
    if billing == "annual":
        return bool(_PER_MONTH.search(sentence)) and not _PER_YEAR.search(sentence)
    return False


def cross_check_need(
    *,
    supported: bool,
    kind: str,
    source_type: str,
    page_date: date | None,
    label: str,
    today: date | None = None,
) -> str | None:
    """What the evaluator agent looks for, or None when the claim is not cross-checked. `label` is the
    claim's label once claims were compared, so a conflict shows."""
    if not supported or kind == "basic":
        return None
    if label == "conflicting" or source_type == "archived copy":
        return ANOTHER_SOURCE
    if source_type == "third-party":
        old = page_date is None or (today or date.today()) - page_date > OLD_AFTER
        return NEWER_SOURCE if old else ANOTHER_SOURCE
    return None


def is_newer(candidate: date | None, source: date | None) -> bool:
    """A page is newer evidence when it has a date and the claim's own page has none or an earlier one."""
    return candidate is not None and (source is None or candidate > source)


def evidence_from(claim: dict[str, Any], page_text: str) -> tuple[str, str] | None:
    """What another page says about the claim's plan: (supports or against, the sentence), or None when it
    says nothing about it. Supports: a sentence naming the plan states the claim's amount. Against: it states
    only other amounts. Only claims with an amount and a plan can be compared this way."""
    amount = claim.get("amount")
    plan = str(claim.get("plan") or "").casefold().removesuffix(" plan").strip()
    if not isinstance(amount, int | float | Decimal) or not plan:
        return None
    wanted = Decimal(str(amount)).normalize()
    against: str | None = None
    for sentence in _SENTENCE.split(page_text):
        if plan not in sentence.casefold():
            continue
        if claim.get("kind") == "price" and (not _MONEY.search(sentence) or _other_billing(claim, sentence)):
            continue  # a price is compared with prices only: "Pro includes 5 seats" says nothing about it
        numbers = numbers_in(sentence)
        if wanted in numbers:
            return SUPPORTS, sentence.strip()
        if numbers and against is None:
            against = sentence.strip()
    return (AGAINST, against) if against else None
