"""Unit prices (spec #21, ticket #23): what one unit of a pricing unit costs on one plan.

Worked out by code from the claims of the evidence matrix, never by a model. The input is a run's claims as
the API shows them. The rules:

- A plan price with included usage: price / included amount, in that inclusion's unit.
- A price already charged per usage unit (pay-as-you-go, per extra unit) is used as listed.
- A per-seat price is a unit price "per seat". A plan with a seat price and included usage appears in both
  groups: the usage group divides the price of one seat by the included usage.
- Only `verified`, `company-claimed` and `conflicting` claims count. Conflicting claims give a low and a high
  unit price, unless the founder picked a source on the review card: then only that source's claim counts.
  When the founder said the card is not a real conflict, each claim counts as its own value (ADR 0009).
  An outdated claim is left out: its newer claim stands in its place.
- Monthly prices only: an annual-only or one-off price is unknown, and so is "contact sales".
- A free plan (a price of 0) has no unit price, so it is listed apart and never pulls a range down to 0.
- Units are matched by a normalised name; a claim with no unit to match goes into its own group.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from pricing_agent.includes import USAGE, plan_key
from pricing_agent.numbers import significant
from pricing_agent.pages import TRIAL

KNOWN = {"verified", "company-claimed", "conflicting"}
SEAT = "seat"
UNMATCHED = "unit not stated"


def normal_unit(unit: Any) -> str:
    """ "Conversations", "per conversation" and "/ conversation" are one unit."""
    text = " ".join(str(unit or "").casefold().replace("/", " ").split())
    for lead in ("per ", "a ", "each "):
        text = text.removeprefix(lead)
    text = text.strip()
    if text.endswith("ies"):
        return text[:-3] + "y"
    if text.endswith("s") and not text.endswith("ss"):
        return text[:-1]
    return text


@dataclass
class _Plan:
    company: str
    plan: str
    prices: list[dict[str, Any]] = field(default_factory=list)
    usages: list[dict[str, Any]] = field(default_factory=list)


def unit_prices(claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The unit prices of a run, one group per pricing unit: `[{"unit", "prices": [...]}]`. Each price is
    `{"company", "plan", "currency", "low", "high", "working", "claim_ids", "citations",
    "unknown"}`; low and high are strings (equal unless claims conflict) and `unknown` is the reason, with no
    low and high, when the unit price cannot be worked out."""
    plans: dict[tuple[str, str], _Plan] = {}
    for claim in claims:
        if claim.get("kind") not in {"price", "included"} or claim.get("label") == "outdated":
            continue
        if _not_picked(claim):
            continue
        if claim["kind"] == "included" and claim.get("inclusion") != USAGE:
            continue
        key = plan_key(claim)
        plan = plans.setdefault(key, _Plan(str(claim.get("company", "")), str(claim.get("plan", ""))))
        (plan.prices if claim["kind"] == "price" else plan.usages).append(claim)

    groups: dict[str, list[dict[str, Any]]] = {}
    for plan in plans.values():
        for unit, entry in _plan_unit_prices(plan):
            groups.setdefault(unit, []).append(entry)
    return [{"unit": unit, "prices": prices} for unit, prices in groups.items()]


def _not_picked(claim: dict[str, Any]) -> bool:
    """A conflicting claim whose review card the founder answered with another source."""
    pick = claim.get("founder_pick")
    return pick is not None and (claim.get("source") or {}).get("id") != pick


def _plan_unit_prices(plan: _Plan) -> list[tuple[str, dict[str, Any]]]:
    out: list[tuple[str, dict[str, Any]]] = []
    usage_unit = next((normal_unit(u.get("unit")) for u in plan.usages if u.get("unit")), "")
    has_monthly = any(_unknown_reason(p) is None for p in plan.prices)
    for price in plan.prices:
        unit = normal_unit(price.get("unit"))
        if has_monthly and _unknown_reason(price) in {"annual price only", "one-off price, not monthly"}:
            continue  # the monthly price is the one used (decided 2026-11-21)
        if (why := _unknown_reason(price)) is not None:
            out.append((unit or usage_unit or UNMATCHED, _unknown(plan, [price], why)))
        elif unit == SEAT:
            out.append((SEAT, _listed(plan, price, "per seat")))
            out.extend(_per_usage(plan, price, "price of one seat"))
        elif unit:
            out.append((unit, _listed(plan, price, f"per {unit}")))
        elif plan.usages:
            out.extend(_per_usage(plan, price, "monthly price"))
        else:
            out.append((UNMATCHED, _unknown(plan, [price], "no unit or included usage to divide by")))
    return _merged(out)


def _unknown_reason(price: dict[str, Any]) -> str | None:
    label, billing = price.get("label"), str(price.get("billing") or "monthly").casefold()
    amount = _amount(price)
    if amount is None:
        if TRIAL.search(str(price.get("value_text") or "")):
            return "free trial: no price"
        return "contact sales: no price on the page"
    if amount == 0:
        return "free plan: no price per unit"  # a 0 in the range would hide the cheapest paid price
    if label not in KNOWN:
        return "price not verified" if label else "price not checked yet"
    if billing == "annual":
        return "annual price only"
    if billing == "one-off":
        return "one-off price, not monthly"
    return None


def _amount(claim: dict[str, Any]) -> Decimal | None:
    try:
        value = Decimal(str(claim["amount"]))
    except (KeyError, InvalidOperation):
        return None
    return value if value.is_finite() else None


def _shown(value: Decimal, currency: Any) -> str:
    return f"{currency or ''}{_text(value)}"


def _text(value: Decimal) -> str:
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _entry(plan: _Plan, low: Decimal, high: Decimal, currency: Any, working: str, claims: list) -> dict:
    if any(c.get("founder_pick") is not None for c in claims):
        working = f"{working} (the source you picked on its review card)"
    return {
        "company": plan.company,
        "plan": plan.plan,
        "currency": currency,
        "low": _text(low),
        "high": _text(high),
        "working": working,
        "claim_ids": [c["id"] for c in claims],
        "citations": _citations(claims),
        "unknown": None,
        "_conflicting": all(
            c.get("label") == "conflicting" and not c.get("founder_dismissed")
            for c in claims
            if c["kind"] == "price"
        ),
    }


def _citations(claims: list[dict[str, Any]]) -> list[int]:
    """The claims' citation numbers, as the evidence matrix shows them."""
    return [c["citation"] for c in claims if "citation" in c]


def _unknown(plan: _Plan, claims: list[dict[str, Any]], why: str) -> dict[str, Any]:
    return {
        "_conflicting": False,
        "company": plan.company,
        "plan": plan.plan,
        "currency": None,
        "low": None,
        "high": None,
        "working": None,
        "claim_ids": [c["id"] for c in claims],
        "citations": _citations(claims),
        "unknown": why,
    }


def _listed(plan: _Plan, price: dict[str, Any], per: str) -> dict[str, Any]:
    value = _amount(price)
    assert value is not None
    working = f"{_shown(value, price.get('currency'))} {per}, as listed"
    return _entry(plan, value, value, price.get("currency"), working, [price])


def _per_usage(plan: _Plan, price: dict[str, Any], what: str) -> list[tuple[str, dict[str, Any]]]:
    """The price divided by the usage the plan includes, once per included unit."""
    amount = _amount(price)
    assert amount is not None
    out: list[tuple[str, dict[str, Any]]] = []
    for usage in plan.usages:
        unit = normal_unit(usage.get("unit")) or UNMATCHED
        included = _amount(usage)
        if usage.get("label") not in KNOWN:
            out.append((unit, _unknown(plan, [price, usage], "included usage not verified")))
        elif not included:
            out.append((unit, _unknown(plan, [price, usage], "included usage has no amount")))
        else:
            result = significant(amount / included)
            working = (
                f"{what} {_shown(amount, price.get('currency'))} ÷ {_text(included)} {unit} included"
                f" = {_shown(result, price.get('currency'))} per {unit}"
            )
            out.append((unit, _entry(plan, result, result, price.get("currency"), working, [price, usage])))
    return out


def _merged(entries: list[tuple[str, dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    """Conflicting claims for the same plan, unit and currency give one unit price with a low and a high."""
    known: dict[tuple[str, str], tuple[str, dict[str, Any]]] = {}
    unknown: list[tuple[str, dict[str, Any]]] = []
    for unit, entry in entries:
        if entry["unknown"]:
            unknown.append((unit, entry))
            continue
        key = (unit, str(entry["currency"]))
        have = known.get(key)
        if have is None or not (entry["_conflicting"] and have[1]["_conflicting"]):
            # Only claims that conflict give a low and a high; two prices of one plan that do not conflict
            # (a base price and an extra-unit price) stay two unit prices.
            known[key if have is None else (unit, f"{key[1]}#{len(known)}")] = (unit, entry)
            continue
        old = have[1]
        known[key] = (
            unit,
            {
                **old,
                "low": _text(min(Decimal(old["low"]), Decimal(entry["low"]))),
                "high": _text(max(Decimal(old["high"]), Decimal(entry["high"]))),
                "working": f"{old['working']}; {entry['working']} (sources conflict)",
                "claim_ids": list(dict.fromkeys([*old["claim_ids"], *entry["claim_ids"]])),
                "citations": list(dict.fromkeys([*old["citations"], *entry["citations"]])),
            },
        )
    return [(u, {k: v for k, v in e.items() if k != "_conflicting"}) for u, e in [*known.values(), *unknown]]


def market_ranges(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The market price range of each pricing unit (ticket #24): the lowest low and the highest high among
    the known unit prices, "known for N of M" where M counts every competitor with a price in that unit, and
    each plan left out of the range listed apart with its reason, so no gap hides inside the range. Unit
    prices in another currency than the one most competitors use are left out until they can be converted.
    The "unit not stated" group is no pricing unit, so it has no range. It describes the market and does not
    suggest a price."""
    out: list[dict[str, Any]] = []
    for group in groups:
        if group["unit"] == UNMATCHED:
            continue
        prices = group["prices"]
        # One vote per competitor; a tie goes to the currency seen first.
        voters = list(dict.fromkeys((p["company"], p["currency"]) for p in prices if not p["unknown"]))
        votes = Counter(currency for _, currency in voters)
        currency = votes.most_common(1)[0][0] if votes else None
        known = [p for p in prices if not p["unknown"] and p["currency"] == currency]
        left_out = [
            {
                "company": p["company"],
                "plan": p["plan"],
                "reason": p["unknown"] or _other_currency(p, currency),
            }
            for p in prices
            if p not in known
        ]
        out.append(
            {
                "unit": group["unit"],
                "currency": currency,
                "low": _text(min(Decimal(p["low"]) for p in known)) if known else None,
                "high": _text(max(Decimal(p["high"]) for p in known)) if known else None,
                "known": len({p["company"] for p in known}),
                "total": len({p["company"] for p in prices}),
                "unknown": left_out,
            }
        )
    return out


def _other_currency(price: dict[str, Any], currency: Any) -> str:
    if price["currency"] is None:
        return "currency not stated"
    return f"price in {price['currency']}, not {currency}"


def known_prices(groups: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    """(pricing unit, unit price) for every unit price that could be worked out."""
    return [(g["unit"], p) for g in groups for p in g["prices"] if not p["unknown"]]


def worked_out_amounts(groups: list[dict[str, Any]]) -> list[str]:
    """The amounts code worked out from the claims, as text: every unit price and every range's low and
    high. Quoting one is quoting the evidence, not naming a price of one's own (bug #35)."""
    prices = [f"{p['low']} {p['high']}" for _, p in known_prices(groups)]
    ranges = [f"{r['low']} {r['high']}" for r in market_ranges(groups) if r["low"] is not None]
    return prices + ranges
