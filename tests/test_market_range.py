"""Market price range (ticket #24): per pricing unit, the lowest and highest known unit prices, "known for
N of M", and the competitors with an unknown unit price listed apart with the reason."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.no_price import suggests_a_price
from pricing_agent.settings import Settings
from pricing_agent.unit_prices import market_ranges, unit_prices
from tests.conftest import PRICING_URL, FakeLLM, FakeNLI, Pages, main_and_evaluator, start_run, tool_steps
from tests.test_unit_prices import price


def by(company: str, *claims: dict[str, Any]) -> list[dict[str, Any]]:
    return [{**c, "company": company} for c in claims]


def range_of(claims: list[dict[str, Any]], unit: str) -> dict[str, Any]:
    return next(r for r in market_ranges(unit_prices(claims)) if r["unit"] == unit)


def test_the_range_says_how_many_competitors_it_covers_and_lists_the_unknown_ones_apart() -> None:
    claims = [
        *by("Fernly", price("49", "seat")),
        *by("Helpwise", price("29", "seat")),
        *by("Gorgias", price(None, "seat")),  # contact sales
    ]
    got = range_of(claims, "seat")
    assert (got["low"], got["high"], got["known"], got["total"]) == ("29", "49", 2, 3)
    assert got["unknown"] == [
        {"company": "Gorgias", "plan": "Pro", "reason": "contact sales: no price on the page"}
    ]


def test_a_unit_only_one_competitor_uses_has_a_range_of_one() -> None:
    got = range_of([*by("Fernly", price("0.99", "resolution"))], "resolution")
    assert (got["low"], got["high"], got["known"], got["total"]) == ("0.99", "0.99", 1, 1)


def test_a_conflicting_unit_price_widens_the_range() -> None:
    claims = [
        *by("Fernly", price("49", "seat", label="conflicting"), price("69", "seat", label="conflicting")),
        *by("Helpwise", price("59", "seat")),
    ]
    got = range_of(claims, "seat")
    assert (got["low"], got["high"], got["known"]) == ("49", "69", 2)


def test_units_are_compared_only_with_the_same_unit() -> None:
    claims = [*by("Fernly", price("49", "seat")), *by("Helpwise", price("0.5", "conversation"))]
    assert {r["unit"]: (r["low"], r["known"]) for r in market_ranges(unit_prices(claims))} == {
        "seat": ("49", 1),
        "conversation": ("0.5", 1),
    }


def test_a_competitor_with_one_known_plan_is_known_and_its_unknown_plan_is_still_listed_apart() -> None:
    claims = by("Fernly", price("49", "seat"), price(None, "seat", plan="Enterprise"))
    got = range_of(claims, "seat")
    assert (got["known"], got["total"]) == (1, 1)
    assert [(u["plan"], u["reason"]) for u in got["unknown"]] == [
        ("Enterprise", "contact sales: no price on the page")
    ]


def test_a_price_in_another_currency_counts_as_unknown_until_it_can_be_converted() -> None:
    claims = [
        *by("Fernly", price("49", "seat")),
        *by("Helpwise", price("39", "seat")),
        *by("Kundo", price("45", "seat", currency="€")),
    ]
    got = range_of(claims, "seat")
    assert (got["currency"], got["known"], got["total"]) == ("$", 2, 3)
    assert got["unknown"][0]["reason"] == "price in €, not $"


def test_the_range_currency_is_the_one_most_competitors_use_not_most_plans() -> None:
    euro_plans = [price(n, "seat", plan=f"P{n}", currency="€") for n in ("10", "20", "30")]
    claims = [
        *by("Kundo", *euro_plans),
        *by("Fernly", price("49", "seat")),
        *by("Helpwise", price("39", "seat")),
    ]
    assert range_of(claims, "seat")["currency"] == "$"


def test_a_price_with_no_currency_stated_is_left_out_with_that_reason() -> None:
    claims = [*by("Fernly", price("49", "seat")), *by("Kundo", price("45", "seat", currency=None))]
    assert range_of(claims, "seat")["unknown"][0]["reason"] == "currency not stated"


def test_the_group_with_no_unit_stated_has_no_range() -> None:
    assert market_ranges(unit_prices(by("Fernly", price("49", None)))) == []


def test_a_range_with_no_known_unit_price_has_no_low_or_high() -> None:
    got = range_of(by("Fernly", price(None, "seat")), "seat")
    assert (got["low"], got["high"], got["known"], got["total"]) == (None, None, 0, 1)


def test_nothing_shown_with_a_range_suggests_a_price() -> None:
    claims = [*by("Fernly", price("49", "seat")), *by("Gorgias", price(None, "seat"))]
    for r in market_ranges(unit_prices(claims)):
        for u in r["unknown"]:
            assert not suggests_a_price(u["reason"], ["$49 per seat"])


def test_a_run_review_includes_the_ranges(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<html><body><p>$49 per seat / month</p></body></html>")
    claim = {"company": "Fernly", "plan": "Pro", "kind": "price", "value_text": "$49 per seat / month",
             "quote": "$49 per seat / month", "unit": "seat", "billing": "monthly"}  # fmt: skip
    fake_llm.script = main_and_evaluator(tool_steps(("record_claim", claim)))
    with TestClient(create_app(settings)) as client:
        run = start_run(client)
        review = client.get(f"/api/runs/{run['id']}/review").json()

    [got] = review["ranges"]
    assert (got["unit"], got["low"], got["high"], got["known"], got["total"]) == ("seat", "49", "49", 1, 1)
