"""Unit price rules (ticket #23): what one unit costs, worked out by code from labelled claims.

The rules are a pure function of the claims as the review API shows them, so the table below feeds it
claims directly; the last test checks the review response of a real run."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.no_price import suggests_a_price
from pricing_agent.settings import Settings
from pricing_agent.unit_prices import unit_prices
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    Pages,
    main_and_evaluator,
    start_run,
    tool_steps,
)

_ids = iter(range(1, 10_000))


def price(amount: str | None, unit: str | None = None, plan: str = "Pro", **more: Any) -> dict[str, Any]:
    return {
        "id": f"c{next(_ids)}", "company": "Fernly", "plan": plan, "kind": "price", "label": "verified",
        "amount": amount, "currency": "$", "unit": unit, "billing": "monthly", **more,
    }  # fmt: skip


def usage(amount: str, unit: str = "conversation", plan: str = "Pro", **more: Any) -> dict[str, Any]:
    return {
        "id": f"c{next(_ids)}", "company": "Fernly", "plan": plan, "kind": "included", "inclusion": "usage",
        "label": "verified", "amount": amount, "currency": None, "unit": unit, "billing": None, **more,
    }  # fmt: skip


def only(claims: list[dict[str, Any]], unit: str) -> list[dict[str, Any]]:
    return next(g["prices"] for g in unit_prices(claims) if g["unit"] == unit)


def test_a_plan_price_is_divided_by_the_usage_the_plan_includes() -> None:
    p, u = price("49"), usage("1000")
    [got] = only([p, u], "conversation")
    assert (got["low"], got["high"], got["unknown"]) == ("0.049", "0.049", None)
    assert got["claim_ids"] == [p["id"], u["id"]]
    assert "$49" in got["working"] and "1000 conversation" in got["working"]


def test_a_per_token_unit_price_is_not_rounded_away() -> None:
    """A price per token is far below a cent: it keeps its significant digits, never a fixed six decimals."""
    [got] = only([price("2"), usage("10000000", "token")], "token")
    assert (got["low"], got["high"]) == ("0.0000002", "0.0000002")
    assert "0.0000002 per token" in got["working"]


def test_a_pay_as_you_go_price_is_used_as_listed() -> None:
    [got] = only([price("0.99", "resolution", plan="Pay as you go")], "resolution")
    assert (got["low"], got["high"]) == ("0.99", "0.99")
    assert "as listed" in got["working"]


def test_a_per_seat_price_is_a_price_per_seat() -> None:
    [got] = only([price("49", "seat")], "seat")
    assert (got["low"], got["high"]) == ("49", "49")


def test_a_mixed_plan_appears_in_the_seat_group_and_the_usage_group() -> None:
    claims = [price("49", "seat"), usage("2000")]
    assert only(claims, "seat")[0]["low"] == "49"
    got = only(claims, "conversation")[0]
    assert got["low"] == "0.0245"
    assert "price of one seat" in got["working"]


def test_conflicting_claims_give_a_low_and_a_high() -> None:
    claims = [price("49", "seat", label="conflicting"), price("59", "seat", label="conflicting")]
    [got] = only(claims, "seat")
    assert (got["low"], got["high"]) == ("49", "59")
    assert len(got["claim_ids"]) == 2


@pytest.mark.parametrize(
    ("claim", "reason"),
    [
        (price("49", "seat", label="unknown"), "not verified"),
        (price(None, "seat"), "contact sales"),
        (price("40", "seat", billing="annual"), "annual price only"),
        (price("49", None), "no unit or included usage"),
    ],
)
def test_a_price_that_cannot_be_used_gives_an_unknown_unit_price_with_the_reason(
    claim: dict[str, Any], reason: str
) -> None:
    [group] = unit_prices([claim])
    [got] = group["prices"]
    assert (got["low"], got["high"]) == (None, None)
    assert reason in got["unknown"]


def test_an_outdated_claim_is_replaced_by_its_newer_claim() -> None:
    old = price("49", "seat", label="outdated", replaced_by="c999")
    new = price("59", "seat")
    [got] = only([old, new], "seat")
    assert (got["low"], got["claim_ids"]) == ("59", [new["id"]])


def test_units_that_do_not_match_form_their_own_groups() -> None:
    groups = unit_prices([price("1", "Conversations", plan="A"), price("2", "per conversation", plan="B"),
                          price("3", "credit", plan="C")])  # fmt: skip
    assert {g["unit"]: len(g["prices"]) for g in groups} == {"conversation": 2, "credit": 1}


def test_a_run_review_includes_the_unit_prices(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(
        PRICING_URL,
        "<html><body><p>$49 / month</p><p>1,000 conversations / month included</p></body></html>",
    )
    plan = {"company": "Fernly", "plan": "Pro"}
    monthly = {**plan, "kind": "price", "value_text": "$49 / month", "quote": "$49 / month"}
    included = {
        **plan,
        "kind": "included",
        "inclusion": "usage",
        "unit": "conversation",
        "value_text": "1,000 conversations / month",
        "quote": "1,000 conversations / month included",
    }
    fake_llm.script = main_and_evaluator(
        tool_steps(("record_claim", {**monthly, "billing": "monthly"}), ("record_claim", included))
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)
        review = client.get(f"/api/runs/{run['id']}/review").json()

    [group] = review["unit_prices"]
    assert group["unit"] == "conversation"
    assert group["prices"][0]["low"] == "0.049"
    assert group["prices"][0]["claim_ids"] == [c["id"] for c in run["claims"]]


def test_two_prices_of_one_plan_that_do_not_conflict_stay_two_unit_prices() -> None:
    claims = [price("49", None), usage("1000"), price("0.10", "conversation")]
    rows = only(claims, "conversation")
    assert sorted(r["low"] for r in rows) == ["0.049", "0.1"]
    assert all("conflict" not in r["working"] for r in rows)


def test_a_monthly_price_is_used_when_the_plan_also_has_an_annual_price() -> None:
    claims = [price("49", "seat"), price("480", "seat", billing="annual")]
    [got] = only(claims, "seat")
    assert (got["low"], got["unknown"]) == ("49", None)


def test_a_claim_with_no_amount_is_contact_sales_even_when_it_is_unknown() -> None:
    [group] = unit_prices([price(None, "seat", label="unknown")])
    assert "contact sales" in group["prices"][0]["unknown"]


def test_nothing_shown_with_a_unit_price_suggests_a_price() -> None:
    claims = [price("49", None), usage("1000"), price(None, "seat", plan="Team")]
    evidence = ["$49 / month", "1,000 conversations / month included"]
    for group in unit_prices(claims):
        for p in group["prices"]:
            # The unit price itself is worked out by code, so its own amount is not an invented one.
            shown = [*evidence, f"{p['low']} {p['high']}"]
            assert not suggests_a_price(p["working"] or p["unknown"], shown)
