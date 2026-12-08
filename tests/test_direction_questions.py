"""Direction questions (ticket #12), through the Run seam.

A scripted main agent calls `ask_founder`; the run waits for the founder's answer through our own API
(`POST /api/runs/{id}/questions/{qid}/answer`, ADR 0005), and the answer goes back to the agent."""

from __future__ import annotations

import json
import re
from dataclasses import replace

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.limits import RunBudget, RunLimits
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_HTML,
    PRICING_URL,
    FakeLLM,
    Pages,
    main_and_evaluator,
    propose,
    tool_call,
    tool_steps,
    wait_for,
)

OPTIONS = ["Chat support agents", "Voice support agents"]


def _asks(question: str = "Which kind of support agent do you sell?", **more: object) -> tuple:
    args = {"question": question, "options": OPTIONS, "default_option": OPTIONS[0], **more}
    return ("ask_founder", args)


def _price() -> tuple:
    return (
        "record_claim",
        {
            "company": "Fernly",
            "plan": "Pro",
            "kind": "price",
            "value_text": "$49 per seat / month",
            "quote": "$49 per seat / month, billed monthly",
        },
    )


def _start(client: TestClient, url: str = PRICING_URL) -> str:
    res = client.post(
        "/api/runs", json={"product_description": "AI support agent for SaaS", "competitor_url": url}
    )
    assert res.status_code == 201
    return res.json()["id"]


def _pending(client: TestClient, run_id: str) -> dict:
    """Wait until the run shows a question that waits for the founder, and return it."""
    found: list[dict] = []

    def waiting() -> bool:
        question = client.get(f"/api/runs/{run_id}").json().get("pending_question")
        if question:
            found.append(question)
        return bool(question)

    wait_for(waiting)
    return found[-1]


def _answer(client: TestClient, run_id: str, question_id: int, answer: str, other: bool = False):
    return client.post(
        f"/api/runs/{run_id}/questions/{question_id}/answer", json={"answer": answer, "other": other}
    )


def _finish(client: TestClient, run_id: str) -> dict:
    wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "running")
    return client.get(f"/api/runs/{run_id}").json()


def _tool_results(llm: FakeLLM) -> list[str]:
    """What the tools returned to the agents, in the order the models saw them."""
    seen: list[str] = []
    for body in llm.requests:
        for message in body.get("messages", []):
            if message.get("role") == "tool" and message["content"] not in seen:
                seen.append(message["content"])
    return seen


def test_a_question_waits_for_the_founders_pick_and_the_agent_gets_the_answer(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(_asks(), _price()))
    with TestClient(create_app(settings)) as client:
        run_id = _start(client)
        question = _pending(client, run_id)
        assert client.get(f"/api/runs/{run_id}").json()["status"] == "running"
        assert question["question"] == "Which kind of support agent do you sell?"
        assert question["options"] == OPTIONS
        assert question["asked_by"] == "main agent"
        assert _answer(client, run_id, question["id"], "Voice support agents").status_code == 200
        run = _finish(client, run_id)

    assert run["status"] == "done"
    assert any(
        json.loads(r).get("answer") == "Voice support agents"
        for r in _tool_results(fake_llm)
        if r.startswith("{")
    )
    assert run["pending_question"] is None
    [asked] = [q for q in run["direction_questions"] if q["kind"] == "direction"]
    assert asked["answer"] == "Voice support agents"
    assert run["records"]["direction_questions"] == 1


def test_the_founder_can_pick_other_and_type_an_answer(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(_asks(), _price()))
    with TestClient(create_app(settings)) as client:
        run_id = _start(client)
        question = _pending(client, run_id)
        assert _answer(client, run_id, question["id"], "Email triage agents", other=True).status_code == 200
        run = _finish(client, run_id)

    [asked] = [q for q in run["direction_questions"] if q["kind"] == "direction"]
    assert asked["answer"] == "Email triage agents"
    assert asked["other"] is True


def test_an_answer_that_is_not_an_option_is_refused_unless_it_is_other(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(_asks(), _price()))
    with TestClient(create_app(settings)) as client:
        run_id = _start(client)
        question = _pending(client, run_id)
        assert _answer(client, run_id, question["id"], "Something else").status_code == 422
        assert _answer(client, run_id, question["id"], "  ", other=True).status_code == 422
        assert _answer(client, run_id, question["id"] + 99, OPTIONS[0]).status_code == 404
        assert _answer(client, run_id, question["id"], OPTIONS[0]).status_code == 200
        assert _answer(client, run_id, question["id"], OPTIONS[1]).status_code == 409  # answered already
        _finish(client, run_id)


def test_another_visitor_cannot_answer_a_question(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(_asks(), _price()))
    with TestClient(create_app(settings)) as owner, TestClient(create_app(settings)) as stranger:
        run_id = _start(owner)
        question = _pending(owner, run_id)
        assert _answer(stranger, run_id, question["id"], OPTIONS[0]).status_code == 404
        assert _answer(owner, run_id, question["id"], OPTIONS[0]).status_code == 200
        _finish(owner, run_id)


def test_no_option_is_marked_recommended_and_there_are_two_to_four_options(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _asks(options=["Chat (Recommended)", "Voice", "Email (recommended)"], default_option="Chat"),
            ("ask_founder", {"question": "One option only?", "options": ["Only"]}),
            ("ask_founder", {"question": "Too many?", "options": list("abcde")}),
            _price(),
        )
    )
    with TestClient(create_app(settings)) as client:
        run_id = _start(client)
        question = _pending(client, run_id)
        assert question["options"] == ["Chat", "Voice", "Email"]
        _answer(client, run_id, question["id"], "Chat")
        run = _finish(client, run_id)

    # One option, and five options: the model is told to ask 2-4, and neither question is shown.
    assert any("Give 2 to 4 different options" in r for r in _tool_results(fake_llm))
    assert len([q for q in run["direction_questions"] if q["kind"] == "direction"]) == 1


def test_code_refuses_a_fourth_question_in_a_run(settings: Settings, fake_llm: FakeLLM, pages: Pages) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(_asks("First?"), _asks("Second?"), _asks("Third?"), _asks("Fourth?"), _price())
    )
    with TestClient(create_app(settings)) as client:
        run_id = _start(client)
        for expected in ("First?", "Second?", "Third?"):
            question = _pending(client, run_id)
            assert question["question"] == expected
            assert _answer(client, run_id, question["id"], OPTIONS[0]).status_code == 200
        run = _finish(client, run_id)

    assert run["status"] == "done"
    asked = [q["question"] for q in run["direction_questions"]]
    assert asked == ["First?", "Second?", "Third?"]  # the fourth was never stored or shown
    assert run["records"]["direction_questions"] == 3
    assert any("3 direction questions" in r for r in _tool_results(fake_llm))


def test_confirming_the_competitors_counts_as_one_of_the_three_questions(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    proposal_kb = {"tool_calls": [tool_call("propose_competitors", {"product_tags": [], "candidates": []})]}

    def proposal(body: dict) -> dict:
        if any(m.get("role") == "tool" for m in body["messages"]):
            return {"content": "Proposed."}
        return proposal_kb

    fake_llm.script = main_and_evaluator(
        tool_steps(_asks("First?"), _asks("Second?"), _asks("Third?"), _price()), proposal=proposal
    )
    with TestClient(create_app(settings)) as client:
        run = propose(client)
        client.post(
            f"/api/runs/{run['id']}/competitors",
            json={"competitors": [{"name": "Fernly", "pricing_url": PRICING_URL}]},
        )
        for expected in ("First?", "Second?"):
            question = _pending(client, run["id"])
            assert question["question"] == expected
            _answer(client, run["id"], question["id"], OPTIONS[0])
        done = _finish(client, run["id"])

    assert [q["kind"] for q in done["direction_questions"]] == ["competitors", "direction", "direction"]
    assert done["records"]["direction_questions"] == 3  # the third ask was refused


def test_each_question_records_whether_it_changed_the_search(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(_asks("Same?"), _asks("Different?"), _asks("Typed?"), _price())
    )
    with TestClient(create_app(settings)) as client:
        run_id = _start(client)
        for answer, other in ((OPTIONS[0], False), (OPTIONS[1], False), ("Email", True)):
            question = _pending(client, run_id)
            _answer(client, run_id, question["id"], answer, other)
        run = _finish(client, run_id)

    changed = [q["changed_search"] for q in run["direction_questions"]]
    assert changed == [False, True, True]  # the agent's default was the first option


def test_a_question_nobody_answers_ends_without_an_answer_and_the_run_goes_on(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(tool_steps(_asks(), _price()))
    impatient = replace(settings, run_limits=RunLimits(max_question_wait_seconds=0.5))
    with TestClient(create_app(impatient)) as client:
        run = _finish(client, _start(client))

    assert run["status"] == "done"
    [asked] = [q for q in run["direction_questions"] if q["kind"] == "direction"]
    assert asked["answer"] is None
    assert asked["changed_search"] is False
    assert [c["label"] for c in run["claims"]] == ["verified"]


def test_the_founders_waiting_time_is_not_counted_against_the_run() -> None:
    now = [0.0]
    budget = RunBudget(RunLimits(max_seconds=10), clock=lambda: now[0])
    now[0] = 4
    budget.begin_wait()
    now[0] = 400  # the founder is thinking
    assert budget.limit_reached() is None
    budget.end_wait()
    now[0] = 405
    assert budget.elapsed() == 9
    now[0] = 406
    assert budget.limit_reached() is not None


def test_a_question_from_the_evaluator_agent_reaches_the_founder_word_for_word(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    question = "Is “Pro” the plan for teams (≥10 seats) — or the one for solo founders?"
    options = ["Teams (≥10 seats)", "Solo founders", "Both, as two plans"]

    def evaluator(body: dict) -> dict:
        tools = [m for m in body["messages"] if m.get("role") == "tool"]
        claim_id = int(re.findall(r"claim_id (\d+)", str(body["messages"]))[0])
        if not tools:
            args = {
                "claim_id": claim_id,
                "question": question,
                "options": options,
                "default_option": options[0],
            }
            return {"tool_calls": [tool_call("relay_question", args)]}
        if len(tools) == 1:
            return {"tool_calls": [tool_call("check_support", {"claim_id": claim_id})]}
        return {"content": "Support check done."}

    fake_llm.script = main_and_evaluator(tool_steps(_price()), evaluator)
    with TestClient(create_app(settings)) as client:
        run_id = _start(client)
        asked = _pending(client, run_id)
        assert asked["question"] == question
        assert asked["options"] == options
        assert asked["asked_by"] == "evaluator agent"
        _answer(client, run_id, asked["id"], "Solo founders")
        run = _finish(client, run_id)

    [stored] = [q for q in run["direction_questions"] if q["kind"] == "direction"]
    assert (stored["question"], stored["options"]) == (question, options)
    assert stored["answer"] == "Solo founders"
    assert stored["changed_search"] is True
    assert [c["label"] for c in run["claims"]] == ["verified"]
