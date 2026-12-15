"""One way to read numbers, shared by the support check and the no-price rule: "49,99" is a decimal comma
and "1,299" a thousands separator, wherever the number is read."""

from __future__ import annotations

from decimal import Decimal

from pricing_agent import no_price
from pricing_agent.evaluator import NOT_SUPPORTED, SupportCheck, numbers_match, support_check, value_in_quote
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


class _NeverAsked:
    def entailment(self, premise: str, hypothesis: str) -> float:
        raise AssertionError("the NLI model should not be asked")

    def wake(self) -> None:
        pass


class _Scores:
    def __init__(self, score: float) -> None:
        self.score = score

    def entailment(self, premise: str, hypothesis: str) -> float:
        return self.score

    def wake(self) -> None:
        pass


PAGE = "Scale For a sales team 99€/ month\n\nper workspace 9,000 credits Free 0€ No card required"


def test_a_price_written_word_for_word_in_the_quote_is_supported_without_the_nli_model() -> None:
    """Seen on a real run (2026-12-15): the NLI model scored "99€/ month per workspace" 0.15 against the quote
    "99€/ month\\n\\nper workspace", though the page says exactly that."""
    claim = {
        "kind": "price",
        "value_text": "99€/ month per workspace",
        "quote": "99€/ month\n\nper workspace",
    }
    check, reason = support_check(claim, PAGE, _NeverAsked())
    assert reason is None
    assert check == SupportCheck(quote_found=True, numbers_match=True, value_in_quote=True)


def test_free_states_a_price_of_zero() -> None:
    assert numbers_match({"value_text": "Free", "amount": 0}, "Free")
    assert not numbers_match({"value_text": "$5", "amount": 5}, "Free")
    assert not numbers_match({"value_text": "Free", "amount": 0}, "Freelancer plan")


def test_a_value_not_in_the_quote_still_goes_to_the_nli_model() -> None:
    claim = {"kind": "price", "value_text": "€99 per workspace, billed monthly", "quote": "99€/ month"}
    check, reason = support_check(claim, PAGE, _Scores(0.1))
    assert reason == NOT_SUPPORTED
    assert check.nli_score == 0.1 and check.value_in_quote is None


def test_a_word_for_word_value_with_a_different_number_is_not_supported() -> None:
    claim = {"kind": "price", "value_text": "99€/ month", "amount": 89, "quote": "99€/ month"}
    _, reason = support_check(claim, PAGE, _Scores(0.99))
    assert reason == NOT_SUPPORTED


def test_a_value_joined_with_dots_or_missing_spaces_is_still_word_for_word() -> None:
    """Both seen on a real run (2026-12-15, Scribbl and Flonnect)."""
    quote = "$13 per user / month\n\nBilled annually, $156 a year"
    assert value_in_quote("$13 per user / month ... Billed annually, $156 a year", quote)
    assert value_in_quote("$0 forever", "$0forever")
    assert not value_in_quote("$13 per user / month ... Billed monthly", quote)
    assert not value_in_quote("...", quote)
