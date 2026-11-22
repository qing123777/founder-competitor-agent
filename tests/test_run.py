"""Run seam: start a run through the API and check the evidence matrix that comes out."""

from __future__ import annotations

import psycopg
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import PRICING_QUOTE, PRICING_URL, FakeLLM, Pages, pricing_page_and_model, wait_for


def _run(client: TestClient, url: str = PRICING_URL) -> dict:
    res = client.post(
        "/api/runs", json={"product_description": "AI support agent for SaaS", "competitor_url": url}
    )
    assert res.status_code == 201
    run_id = res.json()["id"]
    wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "running")
    return client.get(f"/api/runs/{run_id}").json()


def test_a_price_whose_quote_is_on_the_page_is_verified_with_a_citation(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    [claim] = run["claims"]
    assert claim["company"] == "Fernly"
    assert claim["value_text"] == "$49 per seat / month"
    assert claim["label"] == "verified"
    assert claim["citation"] == 1
    assert claim["source_url"] == PRICING_URL


def test_the_model_reads_the_saved_page(settings: Settings, fake_llm: FakeLLM, pages: Pages) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        _run(client)

    first_prompt = str(fake_llm.requests[0]["messages"])
    assert PRICING_QUOTE in first_prompt


def test_a_claim_whose_quote_is_not_on_the_page_is_unknown_not_verified(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm, value_text="$39 per seat / month", quote="$39 per seat / month")
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Quote not found on the saved page"


def test_the_run_survives_an_app_restart(settings: Settings, fake_llm: FakeLLM, pages: Pages) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        cookies = dict(client.cookies)

    with TestClient(create_app(settings), cookies=cookies) as fresh:
        again = fresh.get(f"/api/runs/{run['id']}").json()
    assert again["claims"] == run["claims"]


def test_a_visitor_cannot_see_another_visitors_run(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    app = create_app(settings)
    with TestClient(app) as owner, TestClient(app) as stranger:
        run = _run(owner)
        assert stranger.get(f"/api/runs/{run['id']}").status_code == 404


def test_a_page_that_cannot_be_read_gives_an_unknown_price_with_the_reason(
    settings: Settings, fake_llm: FakeLLM
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _run(client, url="https://missing.example/pricing")

    assert run["status"] == "done"
    [claim] = run["claims"]
    assert claim["company"] == "missing.example"
    assert claim["kind"] == "price"
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Page could not be read: no saved copy of it"
    assert claim["access_state"] == "unreachable"
    assert fake_llm.requests == []


def test_a_run_cut_off_by_a_restart_ends_as_failed_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        client.get("/api/runs/00000000-0000-0000-0000-000000000000")  # get a session cookie
        cookies = dict(client.cookies)
    run_id = "11111111-1111-1111-1111-111111111111"
    with psycopg.connect(settings.database_url) as conn:
        conn.execute(
            "INSERT INTO runs (id, session_id, product_description, status) VALUES (%s, %s, 'x', 'running')",
            (run_id, cookies["sid"]),
        )

    with TestClient(create_app(settings), cookies=cookies) as fresh:
        run = fresh.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "failed"
    assert run["error"] == "The server restarted before the run finished"
