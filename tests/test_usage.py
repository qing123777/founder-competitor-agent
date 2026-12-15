"""Usage per run (#43): model requests and tokens per model, tool calls per tool, outside services and run
time, counted while the run goes on and kept with it."""

from __future__ import annotations

import gzip
import json
import threading
from collections.abc import Iterator
from dataclasses import replace

import httpx
from fastapi.testclient import TestClient

from pricing_agent import llm_pace, usage
from pricing_agent.app import create_app
from pricing_agent.db import Database
from pricing_agent.providers import LLMConfig
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    Pages,
    ask_follow_up,
    follow_up_model,
    pricing_page_and_model,
    start_run,
)


def _model(run: dict, name: str) -> dict:
    return next(m for m in run["usage"]["models"] if m["name"] == name)


def _tools(run: dict) -> dict[str, int]:
    return {t["name"]: t["calls"] for t in run["usage"]["tools"]}


def test_a_run_counts_its_model_requests_tokens_tool_calls_and_outside_services(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(
        pages, fake_llm, value_text="$49 a seat each month"
    )  # reworded: the NLI model is asked
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    assert run["status"] == "done", run
    model = _model(run, "fake-model")
    # Every chat request of the main agent and its evaluator agent, with the tokens each reply reported.
    assert model["calls"] == len(fake_llm.requests)
    assert (model["input_tokens"], model["output_tokens"]) == (10 * model["calls"], 4 * model["calls"])
    tools = _tools(run)
    assert tools["record_claim"] == 1
    assert tools["check_support"] == 1
    assert tools["delegate_task"] == 1  # code spawning the evaluator agent
    assert tools["open_page"] == 1  # a step the run's code takes itself
    services = run["usage"]["services"]
    assert services["pages"] == 1
    assert services["nli"] == 1
    assert (services["searches"], services["scrapfly"], services["wayback"], services["rates"]) == (
        0,
        0,
        0,
        0,
    )


def test_a_follow_ups_model_calls_count_to_its_run(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = start_run(client)
        before = _model(run, "fake-model")["calls"]
        sent = len(fake_llm.requests)
        fake_llm.script = follow_up_model("answer_from_evidence", {"answer": "Per seat.", "citations": [1]})
        ask_follow_up(client, run["id"], "How does Fernly charge?")
        after = client.get(f"/api/runs/{run['id']}").json()

    assert _model(after, "fake-model")["calls"] == before + len(fake_llm.requests) - sent
    assert _tools(after)["answer_from_evidence"] == 1


def test_a_run_that_started_before_usage_was_counted_says_its_counts_are_partial(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = start_run(client)
        assert run["usage"]["partial"] is False
        with Database(settings.database_url).connect() as conn:
            conn.execute("UPDATE runs SET created_at = %s WHERE id = %s", ("2026-12-01T00:00Z", run["id"]))
        old = client.get(f"/api/runs/{run['id']}").json()

    assert old["usage"]["partial"] is True


def test_the_model_that_answered_is_counted_when_the_first_one_fails(
    settings: Settings, fake_llm: FakeLLM, backup_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, backup_llm)
    fake_llm.fail_status = 429
    backup = LLMConfig(backup_llm.base_url, "backup-key-not-real", "backup-model", "Backup LLM")
    with TestClient(create_app(replace(settings, llm_fallbacks=(backup,)))) as client:
        run = start_run(client, PRICING_URL)

    answered = _model(run, "backup-model")
    assert answered["calls"] == len(backup_llm.requests)
    assert answered["output_tokens"] == 4 * answered["calls"]
    # Asked, but it never answered: each request sent counts, with no tokens.
    failed = _model(run, "fake-model")
    assert failed["calls"] == len(fake_llm.rate_limited) + len(fake_llm.requests) > 0
    assert failed["input_tokens"] == failed["output_tokens"] == 0


def test_counts_from_parallel_threads_all_add_up(settings: Settings) -> None:
    db = Database(settings.database_url)
    db.init_schema()
    run_id = "6c1f0f6e-5b8a-4d5e-9a57-2f9b1f0f0001"
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO runs (id, session_id, product_description, status) VALUES (%s, 's', 'x', 'running')",
            (run_id,),
        )
    meter = usage.RunUsage(db, run_id)

    def work() -> None:
        with usage.counting(meter):
            for _ in range(5):
                meter.add(usage.MODEL, "m", 1, 3, 2)
                usage.count_tool("read_page")

    threads = [threading.Thread(target=work) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    shown = usage.read(db, run_id)
    assert shown["models"] == [{"name": "m", "calls": 40, "input_tokens": 120, "output_tokens": 80}]
    assert shown["tools"] == [{"name": "read_page", "calls": 40}]


def test_nothing_is_counted_outside_a_run() -> None:
    usage.count_tool("read_page")  # no run is counting: nothing happens, nothing fails


class _Recorder:
    def __init__(self) -> None:
        self.added: list[tuple[str, str, int, int, int]] = []

    def add(
        self, kind: str, name: str, calls: int = 1, input_tokens: int = 0, output_tokens: int = 0
    ) -> None:
        self.added.append((kind, name, calls, input_tokens, output_tokens))


def _reply_with(
    body: bytes, content_type: str, status: int = 200, headers: dict[str, str] | None = None
) -> httpx.MockTransport:
    """A provider whose reply streams in two pieces, as a real one's does."""
    half = len(body) // 2
    sent = {"content-type": content_type, **(headers or {})}
    return httpx.MockTransport(
        lambda request: httpx.Response(status, stream=_Pieces([body[:half], body[half:]]), headers=sent)
    )


class _Pieces(httpx.SyncByteStream):
    def __init__(self, pieces: list[bytes]) -> None:
        self.pieces = pieces

    def __iter__(self) -> Iterator[bytes]:
        yield from self.pieces


def _send(transport: httpx.BaseTransport, model: str) -> list[tuple[str, str, int, int, int]]:
    """One chat request through the paced client, as a run sends it; returns what it counted."""
    recorder = _Recorder()
    with usage.counting(recorder), httpx.Client(transport=llm_pace.PacedTransport(transport)) as client:  # pyright: ignore[reportArgumentType]
        res = client.post("http://llm.test/v1/chat/completions", json={"model": model, "messages": []})
        res.read()
    return recorder.added


def _stream(*chunks: dict) -> bytes:
    return ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode()


def test_the_paced_client_reads_usage_from_a_streamed_reply() -> None:
    body = _stream(
        {"model": "small-model-0425", "choices": [{"delta": {"content": "the usage of it"}}]},
        {"choices": [], "usage": {"prompt_tokens": 120, "completion_tokens": 7}},
    )
    # The model the reply names is the one that answered.
    assert _send(_reply_with(body, "text/event-stream"), "small-model") == [
        ("model", "small-model-0425", 1, 120, 7)
    ]


def test_the_paced_client_reads_usage_from_a_plain_reply_on_several_lines() -> None:
    body = json.dumps({"choices": [], "usage": {"prompt_tokens": 9, "completion_tokens": 3}}, indent=2)
    assert _send(_reply_with(body.encode(), "application/json"), "big-model") == [
        ("model", "big-model", 1, 9, 3)
    ]


def test_the_paced_client_reads_usage_from_a_compressed_reply() -> None:
    body = gzip.compress(
        _stream({"model": "m", "choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2}})
    )
    assert _send(_reply_with(body, "text/event-stream", headers={"content-encoding": "gzip"}), "m") == [
        ("model", "m", 1, 5, 2)
    ]


def test_a_request_that_fails_or_is_refused_still_counts_with_no_tokens() -> None:
    error = json.dumps({"error": {"message": "down"}}).encode()
    assert _send(_reply_with(error, "application/json", 500), "m") == [("model", "m", 1, 0, 0)]
    # A 429 the client gives up on (it asks for a wait longer than allowed) is a request sent too.
    refused = _reply_with(error, "application/json", 429, headers={"retry-after": "100000"})
    assert _send(refused, "m") == [("model", "m", 1, 0, 0)]
