"""Free plans: a price claim that says "Free" or "$0" is a price of 0, also when the plan's limits follow
("Free for up to 3 users"); a free trial is no price at all. A free plan has no price per unit, so it stays
out of the market range instead of pulling its low end to 0."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.evaluator import numbers_match
from pricing_agent.pages import price_amount_and_currency
from pricing_agent.settings import Settings
from pricing_agent.unit_prices import market_ranges, unit_prices
from tests.conftest import PRICING_URL, FakeLLM, Pages, main_and_evaluator, start_run, tool_steps


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Free", ("0", None)),
        ("Free forever", ("0", None)),
        ("$0", ("0", "$")),
        ("$0 / month", ("0", "$")),
        ("0€ per seat", ("0", "€")),
        # A free plan with its limits: the limit is no price.
        ("Free plan: 100 conversations/month", ("0", None)),
        ("Free for up to 3 users", ("0", None)),
        ("Free (up to 50 chats)", ("0", None)),
        # A free trial is no free plan, and no price.
        ("Free trial", (None, None)),
        ("14-day free trial", (None, None)),
        ("Start your free 14-day trial", (None, None)),
        # A paid price that mentions a trial keeps its price.
        ("$49/month after a 14-day free trial", ("49", "$")),
        ("$49 per seat / month", ("49", "$")),
    ],
)
def test_a_price_value_is_read_as_free_paid_or_no_price(value: str, expected: tuple) -> None:
    assert price_amount_and_currency(value) == expected


def test_a_free_trial_quote_states_no_price_of_zero() -> None:
    assert numbers_match({"value_text": "Free", "amount": 0}, "Free forever")
    assert not numbers_match({"value_text": "Free", "amount": 0}, "Start your free trial")
    assert not numbers_match({"value_text": "Free", "amount": 0}, "Try it free for 14 days")
    assert not numbers_match({"value_text": "Free", "amount": 0}, "Free 14-day trial, no card needed")


def _claim(amount: str, unit: str | None = None, plan: str = "Free", **more: object) -> dict:
    return {
        "id": f"{plan}-{amount}-{unit}", "company": "Fernly", "plan": plan, "kind": "price",
        "label": "verified", "amount": amount, "currency": "$", "unit": unit, "billing": "monthly", **more,
    }  # fmt: skip


def test_a_free_plan_has_no_unit_price_and_stays_out_of_the_market_range() -> None:
    free = _claim("0", "seat")
    pro = _claim("49", "seat", plan="Pro")
    free_usage = {
        "id": "u", "company": "Fernly", "plan": "Free", "kind": "included", "inclusion": "usage",
        "label": "verified", "amount": "100", "currency": None, "unit": "conversation", "billing": None,
    }  # fmt: skip
    groups = unit_prices([free, pro, free_usage])

    seat = next(g["prices"] for g in groups if g["unit"] == "seat")
    by_plan = {p["plan"]: p for p in seat}
    assert by_plan["Free"]["unknown"] == "free plan: no price per unit"
    assert by_plan["Pro"]["low"] == "49"
    [seat_range] = [r for r in market_ranges(groups) if r["unit"] == "seat"]
    assert (seat_range["low"], seat_range["high"]) == ("49", "49")
    assert [u["reason"] for u in seat_range["unknown"]] == ["free plan: no price per unit"]
    # Nothing is divided by the free plan's usage: 0 per conversation would be no price either.
    assert not [p for g in groups if g["unit"] == "conversation" for p in g["prices"] if p["low"] is not None]


def test_a_trial_recorded_as_a_price_is_no_price_and_not_called_contact_sales() -> None:
    trial = _claim("0", plan="Pro", value_text="14-day free trial") | {"amount": None}
    [group] = unit_prices([trial])
    assert group["prices"][0]["unknown"] == "free trial: no price"


PAGE = """<html><body><h1>Pricing</h1>
<div class="plan"><h2>Starter</h2><p>Free for up to 3 users</p></div>
<div class="plan"><h2>Pro</h2><p>$49 per seat / month. Start your free 14-day trial.</p></div>
</body></html>"""


def test_a_run_stores_a_free_plan_as_zero_and_a_trial_as_no_price(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PAGE)

    def claim(plan: str, value: str, quote: str) -> tuple[str, dict]:
        args = {"company": "Fernly", "plan": plan, "kind": "price", "value_text": value, "quote": quote}
        return ("record_claim", args)

    fake_llm.script = main_and_evaluator(
        tool_steps(
            claim("Starter", "Free for up to 3 users", "Free for up to 3 users"),
            # The model reads the trial as a free price: the quote states no price of 0, so it stays unknown.
            claim("Pro", "Free", "Start your free 14-day trial."),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    claims = {c["plan"]: c for c in run["claims"]}
    assert (claims["Starter"]["amount"], claims["Starter"]["label"]) == ("0", "verified")
    assert claims["Pro"]["label"] == "unknown", "a trial quote is no price of 0"
