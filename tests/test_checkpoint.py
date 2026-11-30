"""Run seam: the human checkpoint that ends a run, and the founder's follow-up messages after it."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    Pages,
    follow_up_model,
    main_and_evaluator,
    pricing_page_and_model,
    tool_steps,
    wait_for,
)
from tests.test_run import _run
from tests.test_run_providers import _with_backup_llm

MONEY = re.compile(r"[$€£]\s?\d|\d\s?(?:USD|EUR|GBP|dollars?|euros?)\b", re.IGNORECASE)


def _finished_run(client: TestClient, pages: Pages, fake_llm: FakeLLM) -> dict:
    pricing_page_and_model(pages, fake_llm)
    run = _run(client)
    assert run["status"] == "done", run
    return run


def _ask(client: TestClient, run_id: str, message: str) -> dict:
    res = client.post(f"/api/runs/{run_id}/followups", json={"message": message})
    assert res.status_code == 201, res.text
    return res.json()


# ---- the human checkpoint ----


def test_a_finished_run_waits_at_the_human_checkpoint(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        review = client.get(f"/api/runs/{run['id']}/review").json()

    assert (review["checkpoint"], review["followups"]) == (None, [])


def test_the_founder_presses_ive_reviewed_this_and_it_is_stored(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        res = client.post(f"/api/runs/{run['id']}/checkpoint", json={})
        assert res.status_code == 201
        cookies = dict(client.cookies)

    with TestClient(create_app(settings), cookies=cookies) as fresh:
        checkpoint = fresh.get(f"/api/runs/{run['id']}/review").json()["checkpoint"]
    assert checkpoint["decision"] is None
    assert checkpoint["reviewed_at"]


def test_the_founder_types_a_decision_and_it_is_stored(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    decision = "Price per resolved ticket, not per seat, because Fernly charges per seat."
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        client.post(f"/api/runs/{run['id']}/checkpoint", json={"decision": decision})
        checkpoint = client.get(f"/api/runs/{run['id']}/review").json()["checkpoint"]

    assert checkpoint["decision"] == decision


def test_a_typed_decision_replaces_an_earlier_review(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        client.post(f"/api/runs/{run['id']}/checkpoint", json={})
        client.post(f"/api/runs/{run['id']}/checkpoint", json={"decision": "Per ticket."})
        checkpoint = client.get(f"/api/runs/{run['id']}/review").json()["checkpoint"]

    assert checkpoint["decision"] == "Per ticket."


def test_a_blank_decision_counts_as_reviewed_without_deciding(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        client.post(f"/api/runs/{run['id']}/checkpoint", json={"decision": "   "})
        checkpoint = client.get(f"/api/runs/{run['id']}/review").json()["checkpoint"]

    assert checkpoint["decision"] is None


def test_the_checkpoint_waits_until_the_run_has_finished(settings: Settings, fake_llm: FakeLLM) -> None:
    import psycopg

    with TestClient(create_app(settings)) as client:
        client.get("/api/runs/00000000-0000-0000-0000-000000000000")  # get a session cookie
        run_id = "22222222-2222-2222-2222-222222222222"
        with psycopg.connect(settings.database_url) as conn:
            conn.execute(
                "INSERT INTO runs (id, session_id, product_description, status) "
                "VALUES (%s, %s, 'x', 'running')",
                (run_id, client.cookies["sid"]),
            )
        assert client.post(f"/api/runs/{run_id}/checkpoint", json={}).status_code == 409
        assert client.post(f"/api/runs/{run_id}/followups", json={"message": "hi"}).status_code == 409


def test_a_visitor_cannot_review_or_ask_about_another_visitors_run(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    app = create_app(settings)
    with TestClient(app) as owner, TestClient(app) as stranger:
        run = _finished_run(owner, pages, fake_llm)
        assert stranger.post(f"/api/runs/{run['id']}/checkpoint", json={}).status_code == 404
        assert stranger.get(f"/api/runs/{run['id']}/review").status_code == 404
        assert stranger.post(f"/api/runs/{run['id']}/followups", json={"message": "hi"}).status_code == 404


# ---- follow-ups ----


def test_a_follow_up_answered_from_the_evidence_stays_in_the_same_run(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        before = len(fake_llm.requests)
        fake_llm.script = follow_up_model(
            "answer_from_evidence",
            {"answer": "Fernly charges per seat on its Pro plan.", "citations": [1]},
        )
        reply = _ask(client, run["id"], "How does Fernly charge, per seat or per use?")
        review = client.get(f"/api/runs/{run['id']}/review").json()

    assert reply["kind"] == "answer"
    assert reply["answer"] == "Fernly charges per seat on its Pro plan."
    assert reply["citations"] == [1]
    assert reply["new_run_id"] is None
    assert review["followups"] == [reply]
    # The main agent saw the collected evidence, not a fresh search.
    prompt = str(fake_llm.requests[before]["messages"])
    assert "$49 per seat / month" in prompt
    assert "How does Fernly charge" in prompt


def test_citations_that_are_not_in_the_run_are_dropped(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "Fernly charges per seat.", "citations": [1, 7]}
        )
        reply = _ask(client, run["id"], "How does Fernly charge?")

    assert reply["citations"] == [1]


def test_a_follow_up_needing_new_search_starts_a_new_run(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    new_url = pages.add(
        "https://tallowbot.example/pricing", "<p>Team plan: $0.90 per resolved conversation</p>"
    )
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model("start_new_search", {"competitor_url": new_url})
        reply = _ask(client, run["id"], "Add Tallowbot as a competitor too")

        assert reply["kind"] == "new_run"
        new_id = reply["new_run_id"]
        assert new_id and new_id != run["id"]
        wait_for(lambda: client.get(f"/api/runs/{new_id}").json()["status"] != "running")
        new_run = client.get(f"/api/runs/{new_id}").json()
        old_run = client.get(f"/api/runs/{run['id']}").json()

    assert new_run["product_description"] == run["product_description"]
    assert old_run["claims"] == run["claims"]  # the earlier run is kept as a record
    assert reply["citations"] == []


def test_a_new_search_without_a_usable_web_address_asks_for_one(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model("start_new_search", {"competitor_url": "Tallowbot"})
        reply = _ask(client, run["id"], "Add Tallowbot")

    assert reply["kind"] == "new_run"
    assert reply["new_run_id"] is None
    assert "pricing page" in reply["answer"]


def test_an_off_topic_message_gets_a_short_reply_that_returns_to_the_task(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model("off_topic")
        reply = _ask(client, run["id"], "Write me a poem about cats")

    assert reply["kind"] == "off_topic"
    assert len(reply["answer"]) <= 200
    assert "competitor" in reply["answer"]
    assert reply["new_run_id"] is None


def test_what_should_i_charge_gets_no_price_only_a_pointer_to_the_evidence(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        # Even a model that would happily name a price never gets to.
        fake_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "Charge $45 per seat to undercut Fernly.", "citations": [1]}
        )
        reply = _ask(client, run["id"], "What should I charge?")

    assert reply["kind"] == "no_price"
    assert not MONEY.search(reply["answer"]), reply["answer"]
    assert "evidence matrix" in reply["answer"]
    assert reply["citations"] == [1]


@pytest.mark.parametrize(
    "question",
    [
        "How much should we charge per seat?",
        "Can you recommend a price for us?",
        "What price should I set for my agent?",
        "what would our pricing be, roughly",
    ],
)
def test_other_ways_of_asking_for_a_price_get_no_price_and_never_reach_the_model(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, question: str
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        before = len(fake_llm.requests)
        reply = _ask(client, run["id"], question)

    assert reply["kind"] == "no_price"
    assert not MONEY.search(reply["answer"])
    assert len(fake_llm.requests) == before


def test_a_model_answer_that_suggests_a_price_is_replaced_in_code(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """The question did not ask for a price, but the model gave one anyway: code catches it."""
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model(
            "answer_from_evidence",
            {"answer": "Fernly is $49; I'd go for $39 per seat to win deals.", "citations": [1]},
        )
        reply = _ask(client, run["id"], "Is Fernly expensive?")

    assert reply["kind"] == "no_price"
    assert not MONEY.search(reply["answer"])


def test_a_model_answer_that_advises_a_competitors_price_for_the_founder_is_replaced(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """$49 is in the evidence, but telling the founder to charge it is still a price suggestion."""
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model(
            "answer_from_evidence",
            {"answer": "You should charge $49 per seat, like Fernly.", "citations": [1]},
        )
        reply = _ask(client, run["id"], "Tell me about Fernly")

    assert reply["kind"] == "no_price"
    assert not MONEY.search(reply["answer"])


def test_an_answer_quoting_a_competitors_price_from_the_evidence_is_kept(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model(
            "answer_from_evidence",
            {"answer": "Fernly's Pro plan is $49 per seat / month.", "citations": [1]},
        )
        reply = _ask(client, run["id"], "What does Fernly's Pro plan cost?")

    assert reply["kind"] == "answer"
    assert reply["answer"] == "Fernly's Pro plan is $49 per seat / month."


def _run_with_a_unit_price(client: TestClient, pages: Pages, fake_llm: FakeLLM) -> dict:
    """A $49 plan that includes 1,000 conversations: code works out $0.049 per conversation."""
    pages.add(
        PRICING_URL, "<html><body><p>$49 / month</p><p>1,000 conversations / month included</p></body></html>"
    )
    plan = {"company": "Fernly", "plan": "Pro"}
    fake_llm.script = main_and_evaluator(
        tool_steps(
            ("record_claim", {**plan, "kind": "price", "value_text": "$49 / month", "quote": "$49 / month",
                              "billing": "monthly"}),
            ("record_claim", {**plan, "kind": "included", "inclusion": "usage", "unit": "conversation",
                              "value_text": "1,000 conversations / month",
                              "quote": "1,000 conversations / month included"}),
        )
    )  # fmt: skip
    run = _run(client)
    assert run["status"] == "done", run
    return run


def test_an_answer_quoting_a_unit_price_worked_out_by_code_is_kept(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """$0.049 is in no claim, but code worked it out from two of them: it is evidence, not the agent's
    own number (bug #35)."""
    with TestClient(create_app(settings)) as client:
        run = _run_with_a_unit_price(client, pages, fake_llm)
        fake_llm.requests.clear()
        fake_llm.script = follow_up_model(
            "answer_from_evidence",
            {"answer": "Fernly Pro works out at $0.049 per conversation.", "citations": [1, 2]},
        )
        reply = _ask(client, run["id"], "What does one conversation cost on Fernly?")

    assert (reply["kind"], reply["answer"]) == ("answer", "Fernly Pro works out at $0.049 per conversation.")
    # The model is shown the unit prices, so it quotes them rather than dividing on its own.
    assert "0.049 per conversation" in str(fake_llm.requests[0]["messages"])


def test_an_amount_near_a_unit_price_is_still_replaced(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _run_with_a_unit_price(client, pages, fake_llm)
        fake_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "That is about $0.05 per conversation.", "citations": [1]}
        )
        reply = _ask(client, run["id"], "What does one conversation cost on Fernly?")

    assert reply["kind"] == "no_price"
    assert not MONEY.search(reply["answer"])


def test_a_model_that_answers_without_a_tool_still_goes_through_the_price_check(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = lambda body: {"content": "Go with $59 per seat."}
        reply = _ask(client, run["id"], "Thoughts on Fernly?")

    assert reply["kind"] == "no_price"
    assert not MONEY.search(reply["answer"])


def test_follow_ups_are_kept_in_order_with_the_run(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _finished_run(client, pages, fake_llm)
        fake_llm.script = follow_up_model("off_topic")
        first = _ask(client, run["id"], "What's the weather?")
        second = _ask(client, run["id"], "What should we charge for our product?")
        cookies = dict(client.cookies)

    with TestClient(create_app(settings), cookies=cookies) as fresh:
        review = fresh.get(f"/api/runs/{run['id']}/review").json()
    assert [f["question"] for f in review["followups"]] == [
        "What's the weather?",
        "What should we charge for our product?",
    ]
    assert review["followups"] == [first, second]


def test_a_follow_ups_provider_switch_is_recorded_with_its_run(
    settings: Settings, fake_llm: FakeLLM, backup_llm: FakeLLM, pages: Pages
) -> None:
    """The run reads the page on the first LLM; that one is out of quota by the follow-up."""
    with TestClient(create_app(_with_backup_llm(settings, backup_llm))) as client:
        run = _finished_run(client, pages, fake_llm)
        assert run["provider_switches"] == []
        fake_llm.fail_status = 429
        backup_llm.script = follow_up_model(
            "answer_from_evidence", {"answer": "Fernly charges per seat.", "citations": [1]}
        )
        reply = _ask(client, run["id"], "How does Fernly charge?")
        after = client.get(f"/api/runs/{run['id']}").json()

    assert reply["answer"] == "Fernly charges per seat."
    [switch] = after["provider_switches"]
    assert (switch["kind"], switch["from_provider"], switch["to_provider"]) == (
        "llm",
        "First LLM",
        "Backup LLM",
    )
    assert "429" in switch["reason"]
