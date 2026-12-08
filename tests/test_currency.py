"""Unit prices and ranges in another currency (ticket #26), through the Run seam.

A fake Frankfurter on `fake_web` answers the day's reference rates (base EUR). Each test runs a run with a
$49 plan that includes 1,000 conversations, then reads the review in a chosen currency."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.currency import code_of, convert
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    FakeWeb,
    Pages,
    ask_follow_up,
    follow_up_model,
    main_and_evaluator,
    start_run,
    tool_steps,
)

RATES = {"amount": 1.0, "base": "EUR", "date": "2026-11-27", "rates": {"USD": 1.05, "MYR": 4.62}}
PAGE = "<html><body><p>$49 / month</p><p>1,000 conversations / month included</p></body></html>"


def _days() -> set[str]:
    """The run's day as the database may date it (local or UTC), so the fake answers either."""
    return {date.today().isoformat(), datetime.now(UTC).date().isoformat()}


def _with_rates(settings: Settings, web: FakeWeb, body: dict | None = RATES, status: int = 200) -> Settings:
    for day in _days():
        web.add(f"/v1/{day}", json.dumps(body), status=status, content_type="application/json")
    return replace(settings, rates_url=web.base_url + "/v1")


def _rate_calls(web: FakeWeb) -> int:
    return sum(len(web.calls_to(f"/v1/{day}")) for day in _days())


def _run(client: TestClient, fake_llm: FakeLLM, pages: Pages) -> dict:
    pages.add(PRICING_URL, PAGE)
    plan = {"company": "Fernly", "plan": "Pro"}
    fake_llm.script = main_and_evaluator(
        tool_steps(
            (
                "record_claim",
                {
                    **plan,
                    "kind": "price",
                    "value_text": "$49 / month",
                    "quote": "$49 / month",
                    "billing": "monthly",
                },
            ),
            (
                "record_claim",
                {
                    **plan,
                    "kind": "included",
                    "inclusion": "usage",
                    "unit": "conversation",
                    "value_text": "1,000 conversations / month",
                    "quote": "1,000 conversations / month included",
                },
            ),
        )
    )
    return start_run(client)


def _price(review: dict) -> dict:
    [group] = review["unit_prices"]
    [price] = group["prices"]
    return price


def test_unit_prices_and_ranges_come_back_converted_with_the_rate_its_day_and_source(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        review = client.get(f"/api/runs/{run['id']}/review", params={"currency": "MYR"}).json()
        matrix = client.get(f"/api/runs/{run['id']}").json()

    # 1 USD = 4.62 / 1.05 = 4.4 MYR, so $0.049 per conversation is 0.2156 MYR.
    price = _price(review)
    assert (price["currency"], price["low"], price["high"]) == ("MYR", "0.2156", "0.2156")
    assert price["original"] == {"currency": "$", "low": "0.049", "high": "0.049"}
    [range_] = review["ranges"]
    assert (range_["currency"], range_["low"], range_["high"]) == ("MYR", "0.2156", "0.2156")
    assert review["currency"] == {
        "code": "MYR",
        "date": "2026-11-27",
        "source": "Frankfurter (European Central Bank reference rates)",
        "rates": {"USD": "4.4"},
        "note": None,
    }
    assert "MYR" in review["currencies"]
    # The evidence matrix keeps the prices as the page shows them.
    assert {c["currency"] for c in matrix["claims"] if c["kind"] == "price"} == {"$"}


def test_with_no_currency_the_unit_prices_stay_as_the_pages_show_them(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        review = client.get(f"/api/runs/{run['id']}/review").json()

    assert (_price(review)["currency"], _price(review)["low"], review["currency"]) == ("$", "0.049", None)
    assert _rate_calls(fake_web) == 0  # no rates fetched when none are needed


def test_the_rates_are_fetched_once_and_stored_with_the_run(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        first = client.get(f"/api/runs/{run['id']}/review", params={"currency": "MYR"}).json()
        # The service moves on; a reload still shows the stored rate.
        _with_rates(settings, fake_web, {**RATES, "date": "2026-11-28", "rates": {"USD": 1.0, "MYR": 5.0}})
        again = client.get(f"/api/runs/{run['id']}/review", params={"currency": "MYR"}).json()
        in_usd = client.get(f"/api/runs/{run['id']}/review", params={"currency": "USD"}).json()

    assert _rate_calls(fake_web) == 1
    assert _price(again) == _price(first)
    assert again["currency"]["date"] == "2026-11-27"
    assert (_price(in_usd)["currency"], _price(in_usd)["low"]) == ("USD", "0.049")


def test_a_run_with_no_unit_prices_fetches_no_rates(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    """The review opens in US dollars, so every first look asks for a currency: with nothing to convert,
    the rate service is not called (and a slow or failing one does not hold up the page)."""
    pages.add(PRICING_URL, PAGE)
    fake_llm.script = main_and_evaluator(tool_steps())
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = start_run(client)
        review = client.get(f"/api/runs/{run['id']}/review", params={"currency": "USD"}).json()

    # Only the unknown price of a page with no price: no figure to convert.
    assert all(p["currency"] is None for group in review["unit_prices"] for p in group["prices"])
    assert _rate_calls(fake_web) == 0


def test_when_the_rate_service_fails_the_figures_stay_in_their_own_currency_with_a_note(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    failing = _with_rates(settings, fake_web, {"message": "down"}, status=503)
    with TestClient(create_app(failing)) as client:
        run = _run(client, fake_llm, pages)
        review = client.get(f"/api/runs/{run['id']}/review", params={"currency": "MYR"}).json()

    assert (_price(review)["currency"], _price(review)["low"]) == ("$", "0.049")
    assert review["currency"]["note"].startswith("Exchange rates could not be fetched")


def test_an_unknown_currency_is_refused(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        unknown = client.get(f"/api/runs/{run['id']}/review", params={"currency": "XYZ"})
        malformed = client.get(f"/api/runs/{run['id']}/review", params={"currency": "dollars"})

    assert (unknown.status_code, malformed.status_code) == (400, 400)


def test_a_price_whose_currency_has_no_rate_stays_in_it_with_a_note() -> None:
    def row(company: str, currency: str | None, low: str) -> dict:
        return {"company": company, "plan": "Pro", "currency": currency, "low": low, "high": low,
                "working": "", "claim_ids": [], "citations": [], "unknown": None}  # fmt: skip

    groups = [{"unit": "seat", "prices": [row("Fernly", "$", "49"), row("Kundo", "₽", "900")]}]
    rates = ("2026-11-27", {"EUR": Decimal(1), "USD": Decimal("1.05"), "MYR": Decimal("4.62")})
    out = convert(groups, "MYR", rates)

    fernly, kundo = out["unit_prices"][0]["prices"]
    assert (fernly["currency"], fernly["low"]) == ("MYR", "215.6")
    assert (kundo["currency"], kundo["low"]) == ("₽", "900")
    assert "no reference rate" in kundo["note"]
    [range_] = out["ranges"]
    assert (range_["low"], range_["known"], range_["total"]) == ("215.6", 1, 2)


def test_an_unknown_currency_is_refused_even_when_the_rate_service_fails(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    failing = _with_rates(settings, fake_web, {"message": "down"}, status=503)
    with TestClient(create_app(failing)) as client:
        run = _run(client, fake_llm, pages)
        unknown = client.get(f"/api/runs/{run['id']}/review", params={"currency": "XYZ"})

    assert unknown.status_code == 400


def test_a_currency_as_the_page_shows_it_reads_as_its_code() -> None:
    """One symbol map for the whole agent: the label rules and the conversion read "$" the same way."""
    assert [code_of(c) for c in ("$", "us$", "US$", "€", "rm", "usd", " EUR ")] == [
        "USD",
        "USD",
        "USD",
        "EUR",
        "MYR",
        "USD",
        "EUR",
    ]
    assert code_of("") is None
    assert code_of("dollars") is None


def test_a_per_token_price_keeps_its_precision_when_converted() -> None:
    """Never rounded to a fixed number of decimals: a price per token is far below a cent."""

    def row(company: str, low: str) -> dict:
        return {"company": company, "plan": "Pro", "currency": "$", "low": low, "high": low,
                "working": "", "claim_ids": [], "citations": [], "unknown": None}  # fmt: skip

    groups = [{"unit": "token", "prices": [row("Fernly", "0.0000025"), row("Kundo", "0.0000001")]}]
    rates = ("2026-11-27", {"EUR": Decimal(1), "USD": Decimal("1.05"), "MYR": Decimal("4.62")})
    out = convert(groups, "MYR", rates)

    fernly, kundo = out["unit_prices"][0]["prices"]
    assert (fernly["low"], kundo["low"]) == ("0.000011", "0.00000044")


def test_a_failed_rate_fetch_is_tried_once_per_run_not_on_every_read(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    """The review opens in US dollars and is read again after each card answer: a service that is down
    must not make every read wait for its timeout."""
    failing = _with_rates(settings, fake_web, {"message": "down"}, status=503)
    with TestClient(create_app(failing)) as client:
        run = _run(client, fake_llm, pages)
        reads = [
            client.get(f"/api/runs/{run['id']}/review", params={"currency": "USD"}).json() for _ in range(3)
        ]

    assert _rate_calls(fake_web) == 1
    assert all(r["currency"]["note"].startswith("Exchange rates could not be fetched") for r in reads)


def test_with_conversion_switched_off_no_currency_is_offered_and_no_warning_shown(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    """RATES_URL=off is a choice, not a failure: the review shows prices as the pages do, with no dropdown."""
    off = replace(settings, rates_url=None)
    with TestClient(create_app(off)) as client:
        run = _run(client, fake_llm, pages)
        review = client.get(f"/api/runs/{run['id']}/review", params={"currency": "USD"}).json()

    assert (review["currency"], review["currencies"]) == (None, [])
    assert (_price(review)["currency"], _price(review)["low"]) == ("$", "0.049")


# ---- follow-ups asked while viewing a currency (bug #38) ----


def test_a_follow_up_quoting_the_unit_price_in_the_currency_on_screen_is_kept(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    """The founder reads $0.049 per conversation as euros: the reply quoting that euro figure quotes the
    evidence, so it is kept, and the model is shown the converted figure to quote."""
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        euros = _price(client.get(f"/api/runs/{run['id']}/review", params={"currency": "EUR"}).json())["low"]
        fake_llm.requests.clear()
        answer = f"Fernly Pro works out at €{euros} per conversation."
        fake_llm.script = follow_up_model("answer_from_evidence", {"answer": answer, "citations": [1, 2]})
        reply = ask_follow_up(client, run["id"], "What does one conversation cost on Fernly?", "EUR")

    assert (reply["kind"], reply["answer"]) == ("answer", answer)
    assert f"EUR {euros} per conversation" in str(fake_llm.requests[0]["messages"])


def test_an_invented_amount_is_still_replaced_in_any_currency(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        fake_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "That is about €0.05 per conversation.", "citations": [1]}
        )
        reply = ask_follow_up(client, run["id"], "What does one conversation cost on Fernly?", "EUR")

    assert reply["kind"] == "no_price"


def test_with_no_rates_a_follow_up_sees_the_prices_as_the_pages_show_them(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    """Rates service down: as before #38, the dollar figure is evidence and a euro one is not."""
    failing = _with_rates(settings, fake_web, {"message": "down"}, status=503)
    with TestClient(create_app(failing)) as client:
        run = _run(client, fake_llm, pages)
        dollars = "Fernly Pro works out at $0.049 per conversation."
        fake_llm.script = follow_up_model("answer_from_evidence", {"answer": dollars, "citations": [1, 2]})
        kept = ask_follow_up(client, run["id"], "What does one conversation cost?", "EUR")
        fake_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "About €0.0467 per conversation.", "citations": [1, 2]}
        )
        replaced = ask_follow_up(client, run["id"], "And in euros?", "EUR")

    assert (kept["kind"], replaced["kind"]) == ("answer", "no_price")


def test_a_follow_up_in_an_unknown_currency_is_refused_like_the_review(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        res = client.post(f"/api/runs/{run['id']}/followups", json={"message": "Cost?", "currency": "XYZ"})

    assert res.status_code == 400


def test_an_invented_amount_is_replaced_in_a_currency_named_by_its_code(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    """The founder reads ringgit: the model sees "MYR 0.2156", so a made-up "MYR 0.25" must be caught too."""
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        fake_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "Fernly is MYR 0.2156 per conversation.", "citations": [1, 2]}
        )
        kept = ask_follow_up(client, run["id"], "Cost per conversation?", "MYR")
        fake_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "Kundo is about MYR 0.25 per conversation.", "citations": [1]}
        )
        invented = ask_follow_up(client, run["id"], "And a fair one?", "MYR")

    assert (kept["kind"], invented["kind"]) == ("answer", "no_price")


def test_with_conversion_switched_off_a_follow_up_sees_the_prices_as_the_pages_show_them(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    with TestClient(create_app(replace(settings, rates_url=None))) as client:
        run = _run(client, fake_llm, pages)
        dollars = "Fernly Pro works out at $0.049 per conversation."
        fake_llm.script = follow_up_model("answer_from_evidence", {"answer": dollars, "citations": [1, 2]})
        reply = ask_follow_up(client, run["id"], "What does one conversation cost?", "EUR")

    assert (reply["kind"], reply["answer"]) == ("answer", dollars)


def _answer_in(client: TestClient, fake_llm: FakeLLM, run_id: str, answer: str, currency: str) -> dict:
    fake_llm.script = follow_up_model("answer_from_evidence", {"answer": answer, "citations": [1, 2]})
    return ask_follow_up(client, run_id, "What does one conversation cost?", currency)


def test_a_converted_figure_counts_only_in_the_currency_on_screen_and_may_be_rounded(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    """$0.049 is 0.04667 euros. Rounded as in the issue ("€0.0467") it is kept; written as dollars it is a
    number the evidence never states in dollars, so it is replaced."""
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        rounded = _answer_in(client, fake_llm, run["id"], "About €0.0467 per conversation.", "EUR")
        as_dollars = _answer_in(client, fake_llm, run["id"], "About $0.04667 per conversation.", "EUR")

    assert (rounded["kind"], as_dollars["kind"]) == ("answer", "no_price")


def test_an_invented_amount_after_a_currency_symbol_such_as_rm_is_replaced(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        reply = _answer_in(client, fake_llm, run["id"], "Kundo is about RM 0.25 per conversation.", "MYR")

    assert reply["kind"] == "no_price"


def test_asking_what_to_charge_fetches_no_rates_whatever_the_currency(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    """The founder asks for their own price: the reply is the fixed pointer, so nothing is converted."""
    with TestClient(create_app(_with_rates(settings, fake_web))) as client:
        run = _run(client, fake_llm, pages)
        reply = ask_follow_up(client, run["id"], "What should we charge for our product?", "XYZ")

    assert reply["kind"] == "no_price"
    assert _rate_calls(fake_web) == 0
