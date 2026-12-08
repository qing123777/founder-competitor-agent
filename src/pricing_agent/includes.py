"""What a plan includes (ticket #7), read by code from the claim the main agent records.

A number a plan includes (usage included in a paid plan, a free quota, a seat limit) keeps its amount and
unit, so unit prices can use it. A feature with no number is one line of text, with no amount, and a
plan keeps at most `MAX_FEATURES` of them (the main agent is told to pick those closest to the founder's
product; code enforces the cap).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from pricing_agent.numbers import NUMBER, numbers_in
from pricing_agent.pages import amount_and_currency

# A number with a scale letter right after it, such as 10k or 1.5M: price-parser reads only the digits.
_SCALED = re.compile(NUMBER + r"(?:k|K|M|B|bn)\b")
_UNIT = re.compile(NUMBER + r"\s+([A-Za-z][A-Za-z-]*)")

USAGE = "usage"
FREE_QUOTA = "free quota"
SEATS = "seats"
FEATURE = "feature"
INCLUSIONS = (USAGE, FREE_QUOTA, SEATS, FEATURE)
MAX_FEATURES = 2  # 5 gave 28 claims for one company on a real run (#30)
FEATURE_CAP = (
    f"This plan already has {MAX_FEATURES} key features: no more are kept. Record only the "
    f"{MAX_FEATURES} closest to the founder's product."
)


def as_included(fields: dict[str, Any]) -> dict[str, Any]:
    """An `included` claim as stored. Its amount is read by code from the value as shown, never taken from
    the model. A value with no number is a feature, whatever the model called it; a feature is one line of
    text with no amount, currency or unit."""
    value = " ".join(str(fields.get("value_text", "")).split())
    inclusion = str(fields.get("inclusion") or "").casefold().strip()
    amount, currency = amount_and_currency(value)
    if _SCALED.search(value):  # "10k" read as 10 would be wrong; no amount is better than a wrong one
        amount = None
    if not numbers_in(value) or inclusion == FEATURE:
        return {
            **fields,
            "value_text": value,
            "inclusion": FEATURE,
            "amount": None,
            "currency": None,
            "unit": None,
        }
    if inclusion not in INCLUSIONS:
        inclusion = USAGE
    unit = (
        str(fields.get("unit") or "").strip() or _unit_in(value) or ("seat" if inclusion == SEATS else None)
    )
    return {
        **fields,
        "value_text": value,
        "inclusion": inclusion,
        "amount": Decimal(amount) if amount else None,
        "currency": currency,
        "unit": unit,
    }


def _unit_in(value: str) -> str | None:
    """The word right after the first number, such as "conversations" in "2,000 conversations / month"."""
    match = _UNIT.search(value)
    return match.group(1) if match else None


def plan_key(claim: dict[str, Any]) -> tuple[str, str]:
    """One plan of one company: "Pro plan" and "Pro" are the same plan."""
    company, plan = str(claim.get("company", "")), str(claim.get("plan", ""))
    return company.casefold().strip(), plan.casefold().strip().removesuffix(" plan").strip()


def feature_cap_reached(claim: dict[str, Any], kept: Iterable[dict[str, Any]]) -> bool:
    """True when `claim` is a feature and its plan already has `MAX_FEATURES` among the `kept` claims (those
    not known to have failed their check, so a made-up feature does not take a place)."""
    if claim.get("inclusion") != FEATURE:
        return False
    plan = plan_key(claim)
    same = [c for c in kept if c.get("inclusion") == FEATURE and plan_key(c) == plan]
    return len(same) >= MAX_FEATURES
