"""The NLI service's HTTP side, with a fake classifier in place of the model (#16)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import ThreadingHTTPServer

import httpx
import pytest

from pricing_agent.nli_server import handler
from pricing_agent.providers import HttpNLI, NLIError

KEY = "test-key-not-real"


def _fake_classify(premise: str, hypothesis: str) -> list[dict[str, float | str]]:
    score = 0.9 if hypothesis in premise else 0.1
    return [
        {"label": "entailment", "score": score},
        {"label": "neutral", "score": (1 - score) / 2},
        {"label": "contradiction", "score": (1 - score) / 2},
    ]


@pytest.fixture
def nli_url() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(_fake_classify, KEY))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_the_app_s_nli_client_reads_the_service_s_scores(nli_url: str) -> None:
    nli = HttpNLI(nli_url, KEY)
    assert nli.entailment("Pro costs $49 a month.", "Pro costs $49") == 0.9
    assert nli.entailment("Pro costs $49 a month.", "Pro is free") == 0.1


def test_a_wake_up_needs_no_key_and_scores_nothing(nli_url: str) -> None:
    res = httpx.get(nli_url)
    assert res.status_code == 200
    assert res.json() == {"status": "ready"}


def test_scoring_without_the_key_is_refused(nli_url: str) -> None:
    with pytest.raises(NLIError):
        HttpNLI(nli_url, "wrong-key").entailment("a", "b")
    assert httpx.post(nli_url, json={"inputs": {"text": "a", "text_pair": "b"}}).status_code == 401


def test_a_key_with_non_ascii_characters_is_refused_not_a_crash(nli_url: str) -> None:
    body = {"inputs": {"text": "a", "text_pair": "b"}}
    res = httpx.post(nli_url, json=body, headers={b"Authorization": "Bearer clé-ü".encode()})
    assert res.status_code == 401


@pytest.mark.parametrize(
    "body",
    [{"inputs": {"text": "a"}}, {"inputs": {"text": 1, "text_pair": "b"}}, {"wrong": 1}],
)
def test_a_malformed_request_is_a_400(nli_url: str, body: dict) -> None:
    res = httpx.post(nli_url, json=body, headers={"Authorization": f"Bearer {KEY}"})
    assert res.status_code == 400


def test_an_oversized_request_is_a_400(nli_url: str) -> None:
    body = {"inputs": {"text": "x" * 70_000, "text_pair": "b"}}
    res = httpx.post(nli_url, json=body, headers={"Authorization": f"Bearer {KEY}"})
    assert res.status_code == 400
