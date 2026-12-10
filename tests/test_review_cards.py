"""Review cards (ticket #25), through the Run seam.

Two official pages with no date disagree on the Pro price, so both claims are conflicting and the run has
one card. Each test reads the card from the review, answers it through the API, and checks the unit price,
the matrix and the review."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import FAQ_URL, PRICING_URL, FakeLLM, Pages, main_and_evaluator, tool_steps
from tests.conftest import start_run as _run


def _price(value_text: str, quote: str, source_url: str | None = None) -> tuple:
    args = {
        "company": "Fernly",
        "plan": "Pro",
        "kind": "price",
        "value_text": value_text,
        "quote": quote,
        "unit": "seat",
        "billing": "monthly",
    }
    if source_url:
        args["source_url"] = source_url
    return ("record_claim", args)


def _conflicting_run(client: TestClient, fake_llm: FakeLLM, pages: Pages) -> dict:
    pages.add(PRICING_URL, "<p>Pro: $59 per seat / month</p>")
    pages.add(FAQ_URL, "<p>The Pro plan is $49 per seat / month.</p>")
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _price("$59 per seat / month", "Pro: $59 per seat / month"),
            ("read_page", {"url": FAQ_URL}),
            _price("$49 per seat / month", "The Pro plan is $49 per seat / month.", FAQ_URL),
        )
    )
    return _run(client)


def _review(client: TestClient, run: dict) -> dict:
    return client.get(f"/api/runs/{run['id']}/review").json()


def _answer(client: TestClient, run: dict, card: dict, source_id: int | None):
    return client.post(f"/api/runs/{run['id']}/cards/{card['id']}/answer", json={"source_id": source_id})


def _seat_price(review: dict) -> dict:
    [group] = [g for g in review["unit_prices"] if g["unit"] == "seat"]
    [price] = group["prices"]
    return price


def test_a_conflicting_fact_gives_one_card_with_both_sources_left_in_doubt(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        review = _review(client, run)

    [card] = review["cards"]
    assert (card["company"], card["plan"], card["kind"], card["answer"]) == ("Fernly", "Pro", "price", None)
    assert [s["value_text"] for s in card["sides"]] == ["$59 per seat / month", "$49 per seat / month"]
    assert [s["url"] for s in card["sides"]] == [PRICING_URL, FAQ_URL]
    assert [s["citation"] for s in card["sides"]] == [1, 2]
    assert all(s["quote"] for s in card["sides"])
    # Left in doubt, the unit price keeps a low and a high.
    assert (_seat_price(review)["low"], _seat_price(review)["high"]) == ("49", "59")


def test_a_pick_makes_the_unit_price_use_that_value_and_the_claim_stays_conflicting(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        [card] = _review(client, run)["cards"]
        faq = card["sides"][1]
        res = _answer(client, run, card, faq["source_id"])
        review = _review(client, run)
        matrix = client.get(f"/api/runs/{run['id']}").json()

    assert res.status_code == 200, res.text
    assert res.json()["answer"] == faq["source_id"]
    assert review["cards"][0]["answer"] == faq["source_id"]
    price = _seat_price(review)
    assert (price["low"], price["high"]) == ("49", "49")
    assert price["claim_ids"] == faq["claim_ids"]
    assert "you picked" in price["working"]
    # The matrix keeps both claims conflicting, with the founder's pick on each.
    assert [(c["label"], c["founder_pick"]) for c in matrix["claims"]] == [
        ("conflicting", faq["source_id"]),
        ("conflicting", faq["source_id"]),
    ]


def test_answering_again_replaces_the_answer_and_leave_in_doubt_brings_back_low_and_high(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        [card] = _review(client, run)["cards"]
        _answer(client, run, card, card["sides"][0]["source_id"])
        assert _seat_price(_review(client, run))["low"] == "59"
        _answer(client, run, card, card["sides"][1]["source_id"])
        assert _seat_price(_review(client, run))["low"] == "49"
        _answer(client, run, card, None)
        review = _review(client, run)

    assert review["cards"][0]["answer"] is None
    assert (_seat_price(review)["low"], _seat_price(review)["high"]) == ("49", "59")


def test_a_source_or_card_that_is_not_in_the_run_is_refused(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        [card] = _review(client, run)["cards"]
        wrong_source = _answer(client, run, card, 999_999)
        wrong_card = _answer(client, run, {"id": "c999999"}, None)

    assert (wrong_source.status_code, wrong_card.status_code) == (404, 404)


def test_a_legacy_checkpoint_does_not_lock_review_card_answers(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        [card] = _review(client, run)["cards"]
        signed = client.post(f"/api/runs/{run['id']}/checkpoint", json={"decision": None})
        changed = _answer(client, run, card, card["sides"][0]["source_id"])
        review = _review(client, run)

    assert signed.status_code == 201
    assert changed.status_code == 200
    # Old receipts remain readable, but no longer freeze the current review.
    assert review["checkpoint"] is not None
    assert review["cards"][0]["answer"] == card["sides"][0]["source_id"]


def test_a_price_with_no_billing_and_a_monthly_price_that_conflict_make_one_card_with_both_sides(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Pro: $59 per seat.</p>")
    pages.add(FAQ_URL, "<p>The Pro plan is $49 per seat / month.</p>")
    no_billing = _price("$59 per seat", "Pro: $59 per seat.")
    del no_billing[1]["billing"]
    fake_llm.script = main_and_evaluator(
        tool_steps(
            no_billing,
            ("read_page", {"url": FAQ_URL}),
            _price("$49 per seat / month", "The Pro plan is $49 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        review = _review(client, run)

    assert {c["label"] for c in run["claims"]} == {"conflicting"}
    [card] = review["cards"]
    assert len(card["sides"]) == 2
