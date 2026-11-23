"""One way to read numbers, shared by the support check and the no-price rule: "49,99" is a decimal comma
and "1,299" a thousands separator, wherever the number is read."""

from __future__ import annotations

from decimal import Decimal

from pricing_agent import no_price
from pricing_agent.evaluator import numbers_match
from pricing_agent.numbers import numbers_in


def test_a_decimal_comma_and_a_thousands_comma_are_read_the_same_everywhere() -> None:
    assert numbers_in("49,99 €") == {Decimal("49.99")}
    assert numbers_in("$1,299 per year") == {Decimal("1299")}
    assert numbers_in("$1,200.00 and 1200") == {Decimal("1200")}


def test_the_support_check_matches_a_decimal_comma_with_a_decimal_point() -> None:
    assert numbers_match({"value_text": "€49.99 per seat"}, "Pro: 49,99 € per seat / month")
    assert numbers_match({"value_text": "$1299 per year"}, "Business: $1,299 per year")
    assert not numbers_match({"value_text": "€4999 per seat"}, "Pro: 49,99 € per seat / month")


def test_the_no_price_rule_keeps_an_amount_the_evidence_states_with_a_decimal_comma() -> None:
    evidence = ["49,99 € per seat Pro: 49,99 € per seat / month"]
    assert not no_price.suggests_a_price("Fernly's Pro plan is €49.99 per seat.", evidence)
    assert no_price.suggests_a_price("Fernly's Pro plan is €4999 per seat.", evidence)


def test_the_no_price_rule_keeps_an_amount_the_evidence_states_with_a_thousands_comma() -> None:
    evidence = ["$1,299 per year Business: $1,299 per year"]
    assert not no_price.suggests_a_price("Fernly's Business plan is $1299 per year.", evidence)
    assert no_price.suggests_a_price("Fernly's Business plan is $1.299 per year.", evidence)
