"""Review cards (ticket #25), through the Run seam.

Two official pages with no date disagree on the Pro price, so both claims are conflicting and the run has
one card. Each test reads the card from the review, answers it through the API, and checks the unit price,
the matrix and the review."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.review_cards import cards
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


def _dismiss(client: TestClient, run: dict, card: dict):
    return client.post(
        f"/api/runs/{run['id']}/cards/{card['id']}/answer", json={"source_id": None, "dismissed": True}
    )


def test_not_a_real_conflict_marks_the_card_and_its_claims_and_gives_two_unit_prices(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        [card] = _review(client, run)["cards"]
        res = _dismiss(client, run, card)
        review = _review(client, run)
        matrix = client.get(f"/api/runs/{run['id']}").json()

    assert res.status_code == 200, res.text
    assert (res.json()["dismissed"], res.json()["answer"]) == (True, None)
    # The card stays, so the founder can change their answer.
    assert [(c["id"], c["dismissed"]) for c in review["cards"]] == [(card["id"], True)]
    # The label stays what the agent found; the founder's call is stored beside it.
    assert [(c["label"], c["founder_pick"], c["founder_dismissed"]) for c in matrix["claims"]] == [
        ("conflicting", None, True),
        ("conflicting", None, True),
    ]
    # Both values count as they are: two unit prices, no low and high.
    [group] = [g for g in review["unit_prices"] if g["unit"] == "seat"]
    assert sorted((p["low"], p["high"]) for p in group["prices"]) == [("49", "49"), ("59", "59")]


def test_picking_a_side_or_leave_in_doubt_clears_not_a_real_conflict(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        [card] = _review(client, run)["cards"]
        _dismiss(client, run, card)
        picked = _answer(client, run, card, card["sides"][0]["source_id"]).json()
        _dismiss(client, run, card)
        doubt = _answer(client, run, card, None).json()
        review = _review(client, run)

    assert (picked["dismissed"], picked["answer"]) == (False, card["sides"][0]["source_id"])
    assert (doubt["dismissed"], doubt["answer"]) == (False, None)
    assert review["cards"][0]["dismissed"] is False
    assert (_seat_price(review)["low"], _seat_price(review)["high"]) == ("49", "59")


def test_not_a_real_conflict_with_a_source_is_refused(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _conflicting_run(client, fake_llm, pages)
        [card] = _review(client, run)["cards"]
        res = client.post(
            f"/api/runs/{run['id']}/cards/{card['id']}/answer",
            json={"source_id": card["sides"][0]["source_id"], "dismissed": True},
        )

    assert res.status_code == 422


def test_a_card_is_never_made_with_fewer_than_two_sides() -> None:
    def claim(i: int, source: int, value: str) -> dict:
        return {
            "id": f"c{i}",
            "company": "Betterment",
            "plan": "Premium",
            "kind": "price",
            "label": "conflicting",
            "reason": "Official pages disagree",
            "value_text": value,
            "quote": value,
            "citation": i,
            "source": {"id": source, "url": "https://betterment.com/pricing/", "page_date": None},
        }

    assert cards([claim(1, 7, "0.25%"), claim(2, 7, "0.15%")]) == []
