"""A per-month price shown on a pricing page's yearly view is billed yearly, even when the model says monthly.

Pages such as Chatfuel's and Tidio's open on a Monthly / Yearly switch set to yearly: "$18 per month" with
"Billed yearly, $216/year" on the next line. The monthly price ($20) is on the other view. Code reads the line
after the price, so the mistake is caught whatever the model says (pilot run, 2026-12-16)."""

from pricing_agent.billing import billing_on_page

CHATFUEL = "Business S\nUS$18 per month\nBilled yearly, US$216/year\nUS$20 AI credits / mo"
TIDIO = "Starter\n$33 /mo.\nBilled annually: $390 /yr.\n50 AI + human conversations"
MONTHLY_VIEW = "Business S\nUS$20 per month\nBilled monthly\nUS$20 AI credits / mo"


def price(value_text: str, billing: str | None = "monthly", unit: str | None = "month") -> dict[str, object]:
    return {"kind": "price", "value_text": value_text, "billing": billing, "unit": unit}


def test_a_monthly_figure_followed_by_its_yearly_total_is_billed_yearly() -> None:
    assert billing_on_page(price("US$18 per month"), CHATFUEL, [2]) == "annual"


def test_a_yearly_total_close_to_twelve_months_counts_for_rounded_prices() -> None:
    """$390 a year is $32.50 a month, which the page rounds to $33."""
    assert billing_on_page(price("$33 /mo."), TIDIO, [2]) == "annual"


def test_billed_yearly_with_no_amount_is_billed_yearly() -> None:
    assert billing_on_page(price("$19 per month"), "Pro\n$19 per month\nBilled yearly", [2]) == "annual"


def test_billed_yearly_inside_the_quote_is_billed_yearly() -> None:
    page = "Pro\n$19/mo billed annually\nFor small teams"
    assert billing_on_page(price("$19/mo billed annually"), page, [2]) == "annual"


def test_the_monthly_view_stays_monthly() -> None:
    assert billing_on_page(price("US$20 per month"), MONTHLY_VIEW, [2]) == "monthly"


def test_a_yearly_option_with_a_different_total_leaves_the_monthly_price_alone() -> None:
    """$200 a year is not 12 x $20: the page offers two prices, and $20 is the monthly one."""
    page = "Pro\n$20 per month\nor $200 billed annually"
    assert billing_on_page(price("$20 per month"), page, [2]) == "monthly"


def test_the_next_plans_yearly_line_is_not_read() -> None:
    """A line with another price ends the look-ahead, so a later plan's billing never changes this one."""
    page = "Basic\n$10 per month\nPro\n$20 per month\nBilled yearly, $240/year"
    assert billing_on_page(price("$10 per month"), page, [2]) == "monthly"


def test_a_line_more_than_two_sentences_away_is_not_read() -> None:
    page = "Pro\n$18 per month\nGreat for teams\nUnlimited bots\nAll features\nBilled yearly"
    assert billing_on_page(price("$18 per month"), page, [2]) == "monthly"


def test_an_unset_billing_on_a_monthly_figure_is_corrected_too() -> None:
    assert billing_on_page(price("US$18 per month", billing=None), CHATFUEL, [2]) == "annual"


def test_annual_and_one_off_prices_are_never_changed() -> None:
    assert billing_on_page(price("$216/year", billing="annual", unit="year"), CHATFUEL, [3]) == "annual"
    assert (
        billing_on_page(price("$99 once", billing="one-off", unit=None), "Setup\n$99 once", [2]) == "one-off"
    )


def test_a_yearly_total_is_not_relabelled() -> None:
    """The $216 line is already the yearly price; only a per-month figure is checked."""
    page = "Pro\nUS$216 per year\nBilled yearly"
    assert billing_on_page(price("US$216 per year", billing="monthly", unit="year"), page, [2]) == "monthly"


def test_included_usage_and_bad_sentence_numbers_are_left_alone() -> None:
    included = {
        "kind": "included",
        "value_text": "US$20 AI credits / mo",
        "billing": "monthly",
        "unit": "credit",
    }
    assert billing_on_page(included, CHATFUEL, [4]) == "monthly"
    assert billing_on_page(price("US$18 per month"), CHATFUEL, None) == "monthly"
    assert billing_on_page(price("US$18 per month"), CHATFUEL, [99]) == "monthly"


def test_a_quote_naming_both_billings_keeps_the_models_reading() -> None:
    """One sentence with both prices: code cannot tell which figure goes with which, the model can."""
    page = "Pro: $49 per seat / month billed monthly, or $39 per seat / month billed annually"
    assert billing_on_page(price("$49 per seat / month", unit="seat"), page, [1]) == "monthly"
    annual = price("$39 per seat / month", billing="annual", unit="seat")
    assert billing_on_page(annual, page, [1]) == "annual"
