"""Run history (#33), through the Run seam: a visitor lists the runs their browser made, newest first, and
never another visitor's."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import FakeLLM, Pages, pricing_page_and_model, propose, start_run, tool_turns


def test_a_visitor_lists_their_own_runs_newest_first(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    app = create_app(settings)
    with TestClient(app) as owner, TestClient(app) as stranger:
        first = start_run(owner)
        second = start_run(owner)
        mine = owner.get("/api/runs").json()
        theirs = stranger.get("/api/runs").json()

    assert [r["id"] for r in mine["runs"]] == [second["id"], first["id"]]
    row = mine["runs"][0]
    assert row["product_description"] == "AI support agent for SaaS"
    assert row["status"] == second["status"]
    assert row["created_at"]  # an ISO time the page shows as a date
    assert theirs == {"runs": []}


def test_a_run_waiting_for_the_founder_is_listed_and_opens_but_never_for_another_visitor(
    settings: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = lambda _body: {"content": "Proposed."}  # the main agent proposes nobody; the run waits
    app = create_app(settings)
    with TestClient(app) as owner, TestClient(app) as stranger:
        run = propose(owner)
        listed = owner.get("/api/runs").json()["runs"]
        opened = owner.get(f"/api/runs/{run['id']}")
        theirs = stranger.get(f"/api/runs/{run['id']}")

    assert [(r["id"], r["status"]) for r in listed] == [(run["id"], "awaiting_confirmation")]
    assert opened.status_code == 200
    assert opened.json()["status"] == "awaiting_confirmation"
    assert theirs.status_code == 404


def test_an_out_of_scope_run_is_identified_in_history_instead_of_looking_like_it_waits(
    settings: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = tool_turns(
        [
            (
                "propose_competitors",
                {
                    "ai_agent": False,
                    "product_tags": ["does:sourdough bread subscriptions"],
                    "competitors": [],
                },
            )
        ]
    )
    app = create_app(settings)
    with TestClient(app) as client:
        run = propose(client, "A bakery selling monthly bread boxes")
        listed = client.get("/api/runs").json()["runs"]

    assert run["proposal"]["outside_scope"] is True
    assert listed[0]["outside_scope"] is True
