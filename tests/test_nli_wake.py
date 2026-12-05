"""The deployed NLI service sleeps when idle, so the app wakes it as soon as a run starts (#16)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.providers import HttpNLI
from pricing_agent.settings import Settings
from tests.conftest import FakeNLI, wait_for


def test_waking_the_nli_service_sends_it_one_request(fake_nli: FakeNLI) -> None:
    HttpNLI(fake_nli.url).wake()
    assert fake_nli.wakes == 1
    assert fake_nli.requests == []  # a wake-up scores nothing


def test_waking_an_unreachable_nli_service_raises_nothing() -> None:
    HttpNLI("http://127.0.0.1:9/nli", timeout=1).wake()  # the run goes on; scoring reports the failure later


def test_starting_a_run_wakes_the_nli_service(settings: Settings, fake_nli: FakeNLI) -> None:
    with TestClient(create_app(settings)) as client:
        res = client.post("/api/runs", json={"product_description": "An AI support agent for small shops."})
        assert res.status_code == 201
        wait_for(lambda: fake_nli.wakes >= 1, timeout=10)
