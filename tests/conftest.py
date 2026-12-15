"""Shared test helpers: a throwaway Postgres, a scripted fake LLM, saved pages, and the app."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import sql

from pricing_agent.llm_pace import LLMPace
from pricing_agent.pages import MAX_QUOTE_SENTENCES
from pricing_agent.scope_gate import MARKER as SCOPE_GATE_MARKER
from pricing_agent.settings import Settings


def _pg_bin() -> Path:
    if env := os.environ.get("PG_BIN"):
        return Path(env)
    found = shutil.which("pg_ctl")
    if found:
        return Path(found).parent
    raise RuntimeError("Postgres binaries not found: set PG_BIN to the folder holding pg_ctl and initdb.")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def pg_server() -> Iterator[str]:
    """One throwaway Postgres cluster for the whole test session; returns its admin DSN."""
    bin_dir = _pg_bin()
    data = Path(tempfile.mkdtemp(prefix="pgtest-"))
    port = _free_port()
    subprocess.run(
        [bin_dir / "initdb", "-D", data, "-U", "postgres", "-A", "trust", "-E", "UTF8"],
        check=True,
        capture_output=True,
    )
    options = f"-p {port} -h 127.0.0.1"
    if os.name != "nt":
        # The default socket folder (/var/run/postgresql) is not writable on CI runners.
        options += f" -k {data}"
    started = subprocess.run(
        [bin_dir / "pg_ctl", "-D", data, "-o", options, "-l", data / "log.txt", "-w", "start"],
        # Not captured: the server inherits the pipes and keeps them open, so capturing would hang (Windows).
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if started.returncode != 0:
        log = (data / "log.txt").read_text(errors="replace") if (data / "log.txt").exists() else ""
        raise RuntimeError(f"Postgres did not start. Server log:\n{log}")
    try:
        yield f"postgresql://postgres@127.0.0.1:{port}"
    finally:
        subprocess.run(
            [bin_dir / "pg_ctl", "-D", data, "-m", "immediate", "stop"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        shutil.rmtree(data, ignore_errors=True)


@pytest.fixture
def database_url(pg_server: str) -> Iterator[str]:
    """A fresh, empty database per test, dropped afterwards."""
    name = "t_" + uuid.uuid4().hex[:12]
    with psycopg.connect(pg_server + "/postgres", autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    yield f"{pg_server}/{name}"
    with psycopg.connect(pg_server + "/postgres", autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


# ---- scripted fake LLM (OpenAI-compatible), as in the 2026-11-21 Hermes sandbox ----

Script = Callable[[dict], dict]


def tool_call(name: str, args: dict) -> dict:
    return {"id": "call_1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


_NUMBERED = re.compile(r"^\[(\d+)\] (.*)$", re.MULTILINE)
_READER_PAGE = re.compile(r"Saved page from (\S+):\n\n(.*)", re.DOTALL)
# Pages that page readers were shown, by address. Since #37 a page opened with read_page goes to a page
# reader, not into the main agent's conversation; tests that still script the main agent to record a claim
# from such a page cite its sentences from here. Emptied before each test, since tests reuse addresses.
_read_by_readers: dict[str, str] = {}


@pytest.fixture(autouse=True)
def _forget_reader_pages() -> None:
    _read_by_readers.clear()


def _note_reader_page(body: dict) -> None:
    for m in body.get("messages", []):
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            if found := _READER_PAGE.search(m["content"]):
                _read_by_readers[found.group(1)] = found.group(2)
            return


def _page_shown(body: dict, source_url: str | None) -> dict[int, str]:
    """The numbered sentences of a page as the agent was shown it: the first page in its task, a page it
    opened with read_page before #37, or a page a page reader was shown."""
    _note_reader_page(body)
    task, opened = "", dict(_read_by_readers)
    for m in body.get("messages", []):
        content = m.get("content")
        if not isinstance(content, str):
            continue
        if m.get("role") == "user" and not task:
            task = content
        elif m.get("role") == "tool":
            try:
                result = json.loads(content)
            except ValueError:
                continue
            if isinstance(result, dict) and "url" in result and "text" in result:
                opened[result["url"]] = str(result["text"])
    page = opened.get(source_url, task) if source_url else task
    return {int(n): s for n, s in _NUMBERED.findall(page)}


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("|", " ")).strip()


def cite(body: dict, quote: str, source_url: str | None = None) -> list[int]:
    """The sentence numbers a model reading the page would name for `quote`: the fewest sentences next to
    each other that hold it. Fails the test when the page has no such sentences."""
    shown = _page_shown(body, source_url)
    want = _squash(quote)
    for size in range(1, MAX_QUOTE_SENTENCES + 1):
        for first in sorted(shown):
            run = [shown.get(first + i) for i in range(size)]
            if None not in run and want in _squash(" ".join(run)):  # type: ignore[arg-type]
                return list(range(first, first + size))
    raise AssertionError(f"No sentences on the page hold the quote {quote!r}")


def cited(spec: dict, body: dict) -> dict:
    """The model's reply with each record_claim written by sentence numbers, as the main agent sends it. A
    script may write a claim's `quote` instead: the fake model then names the sentences of the page it was
    shown that hold it. A quote no sentences hold fails the test: name wrong sentences with `sentences`."""
    calls = []
    for call in spec.get("tool_calls") or []:
        args = json.loads(call["function"]["arguments"])
        if call["function"]["name"] == "record_claim" and "quote" in args and "sentences" not in args:
            args["sentences"] = cite(body, args.pop("quote"), args.get("source_url"))
            call = {**call, "function": {**call["function"], "arguments": json.dumps(args)}}
        calls.append(call)
    return {**spec, "tool_calls": calls} if calls else spec


def _has_tool_result(body: dict) -> bool:
    return any(m.get("role") == "tool" for m in body.get("messages", []))


def is_evaluator_request(body: dict) -> bool:
    """The evaluator agent is a Hermes subagent; its task names the claim it must check."""
    return "Support check for claim_id" in str(body.get("messages", []))


def record_claim_then_stop(**claim: object) -> Script:
    """A model that records one claim with the given fields, then ends its turn."""

    def script(body: dict) -> dict:
        if _has_tool_result(body):
            return {"content": "Recorded the claims."}
        return {"tool_calls": [tool_call("record_claim", claim)]}

    return script


def evaluator_runs_the_support_check(body: dict) -> dict:
    """The evaluator agent's model: call check_support for the claim in its task, then report."""
    if _has_tool_result(body):
        return {"content": "Support check done."}
    claim_id = int(re.findall(r"claim_id (\d+)", str(body["messages"]))[0])
    return {"tool_calls": [tool_call("check_support", {"claim_id": claim_id})]}


def tool_steps(*calls: tuple[str, dict]) -> Script:
    """A main agent that makes the given tool calls one per turn, in order, then ends its turn."""

    def script(body: dict) -> dict:
        done = sum(1 for m in body.get("messages", []) if m.get("role") == "tool")
        if done >= len(calls):
            return {"content": "Done."}
        name, args = calls[done]
        return {"tool_calls": [tool_call(name, args)]}

    return script


def follow_up_model(name: str, args: dict | None = None) -> Script:
    """The main agent's model for a founder's follow-up: call one follow-up tool, then end its turn."""

    def script(body: dict) -> dict:
        if _has_tool_result(body):
            return {"content": "Done."}
        return {"tool_calls": [tool_call(name, args or {})]}

    return script


def is_proposal_request(body: dict) -> bool:
    """The main agent proposing competitors, before any price search; its task says so."""
    return "Propose competitors" in str(body.get("messages", []))


def is_page_reader_request(body: dict) -> bool:
    """A page reader: the short conversation that reads one page the main agent opened with read_page."""
    messages = body.get("messages", [])
    first_user = next((str(m.get("content")) for m in messages if m.get("role") == "user"), "")
    return first_user.startswith("Read this one page for the main agent")


def reader_records_nothing(body: dict) -> dict:
    return {"content": "Nothing more to look for."}


def main_and_evaluator(
    main: Script,
    evaluator: Script = evaluator_runs_the_support_check,
    proposal: Script | None = None,
    reader: Script = reader_records_nothing,
) -> Script:
    """One fake model serves every agent, as in the app: each request goes to its sender's script."""

    def script(body: dict) -> dict:
        if proposal is not None and is_proposal_request(body):
            return proposal(body)
        if is_evaluator_request(body):
            return evaluator(body)
        return reader(body) if is_page_reader_request(body) else main(body)

    return script


def tool_turns(*turns: list[tuple[str, dict]]) -> Script:
    """A main agent that makes each turn's tool calls together (Hermes may run them in parallel), one turn
    after another, then ends its turn."""

    def script(body: dict) -> dict:
        messages = body.get("messages", [])
        done = sum(1 for m in messages if m.get("role") == "assistant" and m.get("tool_calls"))
        if done >= len(turns):
            return {"content": "Done."}
        calls = [
            {
                "id": f"call_{done}_{i}",
                "type": "function",
                "function": {"name": n, "arguments": json.dumps(a)},
            }
            for i, (n, a) in enumerate(turns[done])
        ]
        return {"tool_calls": calls}

    return script


# ---- competitors found by web search ----


def web_company(name: str, tags: list[str], *, what: str = "", site: str | None = None) -> dict:
    """A candidate as the main agent hands it to propose_competitors: found by web search, with its site,
    pricing page and kind:value tags."""
    site = site or f"https://{name.lower().replace(' ', '-')}.example"
    return {
        "name": name,
        "website": site,
        "pricing_url": f"{site}/pricing",
        "what_it_does": what,
        "tags": tags,
    }


def search_hits(companies: list[dict]) -> list[dict]:
    """Tavily hits returning each company's site, so code keeps the company when the model names it."""
    return [
        {"title": c["name"], "url": c["website"] + "/", "content": c.get("what_it_does") or ""}
        for c in companies
    ]


def web_proposal(product_tags: list[str], competitors: list[dict], query: str = "AI support agent") -> Script:
    """The main agent searches the web once, then proposes `competitors` for a product with `product_tags`."""
    return tool_turns(
        [("search_web", {"query": query})],
        [("propose_competitors", {"product_tags": product_tags, "competitors": competitors})],
    )


def ask_follow_up(client: TestClient, run_id: str, message: str, currency: str | None = None) -> dict:
    """The founder asks a follow-up on a finished run, reading unit prices in `currency` (None: as the
    pages show them)."""
    res = client.post(f"/api/runs/{run_id}/followups", json={"message": message, "currency": currency})
    assert res.status_code == 201, res.text
    return res.json()


RateLimit = Callable[[dict], float | None]
"""Decides whether a chat request is answered with HTTP 429: the Retry-After seconds, or None to answer it."""


def is_scope_gate_request(body: dict) -> bool:
    """The scope gate's one model call before a proposal: is the description an AI agent product?"""
    return SCOPE_GATE_MARKER in str(body.get("messages", []))


def gate_answers(in_scope: bool, reason: str = "") -> Script:
    """The scope gate's model, answering `in_scope` with the JSON the gate asks for."""

    def script(body: dict) -> dict:
        return {"content": json.dumps({"in_scope": in_scope, "reason": reason or "scripted"})}

    return script


@dataclass
class FakeLLM:
    """A scripted OpenAI-style model. The scope gate's request (one per proposal) goes to `scope_gate`, in
    scope by default, and is kept in `gate_requests`, so `requests` and `script` see only the agents. A
    `scope_gate` reply holding `fail_status` is answered with that HTTP status."""

    base_url: str
    script: Script
    requests: list[dict] = field(default_factory=list)
    scope_gate: Script = field(default_factory=lambda: gate_answers(True))
    gate_requests: list[dict] = field(default_factory=list)
    fail_status: int | None = None
    rate_limit: RateLimit | None = None
    rate_limited: list[dict] = field(default_factory=list)  # the chat requests answered with 429


def per_window_quota(requests: int, seconds: float) -> RateLimit:
    """A free provider's per-minute limit: at most `requests` chat requests in any `seconds`, else 429."""
    answered: list[float] = []
    lock = threading.Lock()

    def limit(body: dict) -> float | None:
        with lock:
            now = time.monotonic()
            answered[:] = [t for t in answered if t > now - seconds]
            if len(answered) >= requests:
                return answered[0] + seconds - now
            answered.append(now)
            return None

    return limit


def first_requests_limited(count: int, retry_after: float, which: Callable[[dict], bool]) -> RateLimit:
    """HTTP 429 for the first `count` chat requests that `which` picks, as when another client of the same
    account used up the minute."""
    left = [count]
    lock = threading.Lock()

    def limit(body: dict) -> float | None:
        with lock:
            if which(body) and left[0] > 0:
                left[0] -= 1
                return retry_after
            return None

    return limit


def _handler_for(llm: FakeLLM) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def _send(self, mime: str, payload: bytes) -> None:
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            self._send(
                "application/json", json.dumps({"object": "list", "data": [{"id": "fake-model"}]}).encode()
            )

        def _answer_gate(self, body: dict) -> None:
            llm.gate_requests.append(body)
            spec = llm.scope_gate(body)
            status = spec.get("fail_status") or llm.fail_status
            if status:
                self.send_response(int(status))
                payload = json.dumps({"error": {"message": "provider down"}}).encode()
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            reply = {
                "id": "g",
                "object": "chat.completion",
                "created": 1,
                "model": body.get("model", "fake-model"),
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": spec.get("content")},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
            }
            self._send("application/json", json.dumps(reply).encode())

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if "messages" not in body:  # Hermes probes the endpoint first; not a chat request
                self._send("application/json", b"{}")
                return
            if is_scope_gate_request(body):
                self._answer_gate(body)
                return
            retry_after = llm.rate_limit(body) if llm.rate_limit else None
            if retry_after is not None:
                llm.rate_limited.append(body)
            else:
                llm.requests.append(body)
                _note_reader_page(body)
            if llm.fail_status or retry_after is not None:  # a provider that is down or out of quota
                self.send_response(llm.fail_status or 429)
                payload = json.dumps({"error": {"message": "quota exceeded", "type": "rate_limit"}}).encode()
                self.send_header("Content-Type", "application/json")
                if retry_after is not None:
                    self.send_header("Retry-After", str(max(1, round(retry_after))))
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            spec = cited(llm.script(body), body)
            msg: dict = {"role": "assistant", "content": spec.get("content")}
            finish = "stop"
            if spec.get("tool_calls"):
                msg["tool_calls"] = spec["tool_calls"]
                finish = "tool_calls"
            usage = {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}
            if body.get("stream"):
                delta = {"role": "assistant", "content": msg["content"] or ""}
                if spec.get("tool_calls"):
                    delta["tool_calls"] = [{**tc, "index": i} for i, tc in enumerate(spec["tool_calls"])]
                chunks = [
                    {
                        "id": "c",
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": body.get("model", "fake-model"),
                        "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
                    },
                    {
                        "id": "c",
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": body.get("model", "fake-model"),
                        "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                        "usage": usage,
                    },
                ]
                data = "".join("data: " + json.dumps(c) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
                self._send("text/event-stream", data.encode())
            else:
                self._send(
                    "application/json",
                    json.dumps(
                        {
                            "id": "c",
                            "object": "chat.completion",
                            "created": 1,
                            "model": body.get("model", "fake-model"),
                            "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                            "usage": usage,
                        }
                    ).encode(),
                )

    return Handler


@pytest.fixture
def fake_llm() -> Iterator[FakeLLM]:
    llm = FakeLLM(base_url="", script=lambda body: {"content": "No script set."})
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_for(llm))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    llm.base_url = f"http://127.0.0.1:{server.server_port}/v1"
    yield llm
    server.shutdown()


# ---- saved pages served by the fake fetch provider ----


@dataclass
class Pages:
    root: Path

    def _index(self, file: str) -> dict:
        path = self.root / file
        return json.loads(path.read_text()) if path.exists() else {}

    def _write(self, file: str, index: dict) -> None:
        (self.root / file).write_text(json.dumps(index))

    def add(self, url: str, html: str) -> str:
        index = self._index("index.json")
        name = f"page{len(index)}.html"
        (self.root / name).write_text(html, encoding="utf-8")
        index[url] = name
        self._write("index.json", index)
        return url

    def add_refusal(self, url: str, reason: str, access_state: str = "blocked") -> str:
        """A page saved as refused: reading it gives this access state and reason, as a live fetch would."""
        index = self._index("index.json")
        index[url] = {"access_state": access_state, "reason": reason}
        self._write("index.json", index)
        return url

    def add_archived_copy(self, url: str, html: str, timestamp: str) -> str:
        """An archived copy of `url` taken at `timestamp` (Wayback style, such as 20250503120000)."""
        index = self._index("archive.json")
        name = f"archived{len(index)}.html"
        (self.root / name).write_text(html, encoding="utf-8")
        index[url] = {"file": name, "timestamp": timestamp}
        self._write("archive.json", index)
        return url


@pytest.fixture
def pages(tmp_path: Path) -> Pages:
    root = tmp_path / "pages"
    root.mkdir()
    return Pages(root)


# ---- fake NLI provider: speaks the Hugging Face text-classification format, like the real one ----


@dataclass
class FakeNLI:
    """Scores each (premise, hypothesis) pair with `entailment(premise, hypothesis)`."""

    url: str
    entailment: Callable[[str, str], float] = lambda premise, hypothesis: 0.97
    before_answer: Callable[[], None] = lambda: None
    requests: list[dict] = field(default_factory=list)
    wakes: int = 0  # GET requests: the app waking the NLI service before it needs it


def _nli_handler_for(nli: FakeNLI) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            nli.wakes += 1
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            nli.requests.append(body)
            nli.before_answer()
            pair = body["inputs"]
            score = nli.entailment(pair["text"], pair["text_pair"])
            rest = (1 - score) / 2
            labels = [
                {"label": "entailment", "score": score},
                {"label": "neutral", "score": rest},
                {"label": "contradiction", "score": rest},
            ]
            payload = json.dumps(sorted(labels, key=lambda x: -x["score"])).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    return Handler


@pytest.fixture
def fake_nli() -> Iterator[FakeNLI]:
    nli = FakeNLI(url="")
    server = ThreadingHTTPServer(("127.0.0.1", 0), _nli_handler_for(nli))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    nli.url = f"http://127.0.0.1:{server.server_port}/nli"
    yield nli
    server.shutdown()


@pytest.fixture
def settings(
    database_url: str, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, tmp_path: Path
) -> Settings:
    return Settings(
        database_url=database_url,
        llm_base_url=fake_llm.base_url,
        llm_api_key="fake-key-not-real",
        llm_model="fake-model",
        fetch_fixture_dir=pages.root,
        hermes_home=tmp_path / "hermes",
        nli_url=fake_nli.url,
        # Fake providers have no per-minute limit; tests that pace requests set their own (test_llm_pace.py).
        llm_pace=LLMPace(requests_per_window=10_000),
    )


def wait_for(check: Callable[[], bool], timeout: float = 120) -> None:
    end = time.time() + timeout
    while time.time() < end:
        if check():
            return
        time.sleep(0.1)
    raise AssertionError("condition not met in time")


def start_run(client: TestClient, url: str = "https://fernly.example/pricing") -> dict:
    """Start a run through the API, wait for it to end, and return it."""
    res = client.post(
        "/api/runs", json={"product_description": "AI support agent for SaaS", "competitor_url": url}
    )
    assert res.status_code == 201
    run_id = res.json()["id"]
    wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "running")
    return client.get(f"/api/runs/{run_id}").json()


def propose(client: TestClient, description: str = "AI support agent for SaaS") -> dict:
    """Start a run from a description alone, wait for the main agent's competitor proposal, return the run."""
    res = client.post("/api/runs", json={"product_description": description})
    assert res.status_code == 201, res.text
    run_id = res.json()["id"]
    wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "proposing")
    return client.get(f"/api/runs/{run_id}").json()


def confirm(client: TestClient, run_id: str, competitors: list[dict]) -> dict:
    """Confirm the competitor list, wait for the price search to end, and return the run."""
    res = client.post(f"/api/runs/{run_id}/competitors", json={"competitors": competitors})
    assert res.status_code == 200, res.text
    wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "running")
    return client.get(f"/api/runs/{run_id}").json()


def read_progress(
    client: httpx.Client, run_id: str, last_event_id: int | None = None, stop_after: int | None = None
) -> tuple[list[dict], dict | None]:
    """Read a run's progress stream to its end, or until `stop_after` progress events. Returns the progress
    events and the end event (None when it stopped first). Only a real server (`serve`) streams a run still
    going: the test client buffers a stream until it ends."""
    headers = {"Last-Event-ID": str(last_event_id)} if last_event_id is not None else {}
    events: list[dict] = []
    end = None
    with client.stream("GET", f"/api/runs/{run_id}/progress", headers=headers, timeout=30) as res:
        assert res.status_code == 200
        kind, data = "message", ""
        for line in res.iter_lines():
            if line.startswith("event:"):
                kind = line.removeprefix("event:").strip()
            elif line.startswith("data:"):
                data += line.removeprefix("data:").strip()
            elif not line and data:
                if kind == "progress":
                    events.append(json.loads(data))
                    if len(events) == stop_after:
                        break
                elif kind == "end":
                    end = json.loads(data)
                kind, data = "message", ""
    return events, end


@contextmanager
def serve(app: FastAPI) -> Iterator[str]:
    """The app on a real port, for a browser or a stream read while the run goes on. Yields its base URL."""
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        wait_for(lambda: server.started, timeout=10)
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


# ---- the standard example: one competitor's pricing page and a model that reads it ----

PRICING_URL = "https://fernly.example/pricing"
FAQ_URL = "https://fernly.example/faq"  # a second official page
PRICING_HTML = """<html><body><h1>Pricing</h1>
<div class="plan"><h2>Pro</h2><p>$49 per seat / month, billed monthly</p></div>
</body></html>"""
PRICING_QUOTE = "$49 per seat / month, billed monthly"


def pricing_page_and_model(
    pages: Pages,
    fake_llm: FakeLLM,
    *,
    value_text: str = "$49 per seat / month",
    quote: str = PRICING_QUOTE,
) -> None:
    """Save Fernly's pricing page and script the main agent to record one Pro price claim from it; the
    evaluator agent then runs the support check on it."""
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(company="Fernly", plan="Pro", kind="price", value_text=value_text, quote=quote)
    )


# ---- provider fallback: a second fake LLM, and a fake web for live fetch, Scrapfly and search APIs ----


@pytest.fixture
def backup_llm() -> Iterator[FakeLLM]:
    """A second fake LLM, for the next provider in the chain."""
    llm = FakeLLM(base_url="", script=lambda body: {"content": "No script set."})
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_for(llm))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    llm.base_url = f"http://127.0.0.1:{server.server_port}/v1"
    yield llm
    server.shutdown()


@dataclass
class Route:
    body: str = ""
    status: int = 200
    content_type: str = "text/html; charset=utf-8"
    headers: dict[str, str] = field(default_factory=dict)


@dataclass
class FakeWeb:
    """One local server standing in for websites and for the Scrapfly and search APIs.

    Routes are keyed by path; `requests` records (method, path with query, body) for every call."""

    base_url: str = ""
    routes: dict[str, Route] = field(default_factory=dict)
    requests: list[tuple[str, str, str]] = field(default_factory=list)

    def add(self, path: str, body: str = "", **route: Any) -> str:
        self.routes[path] = Route(body=body, **route)
        return self.base_url + path

    def calls_to(self, path: str) -> list[tuple[str, str, str]]:
        return [r for r in self.requests if r[1].split("?")[0] == path]


def _web_handler(web: FakeWeb) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def _serve(self, method: str) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length).decode() if length else ""
            web.requests.append((method, self.path, body))
            route = web.routes.get(self.path.split("?")[0], Route(body="Not found", status=404))
            payload = route.body.encode()
            self.send_response(route.status)
            self.send_header("Content-Type", route.content_type)
            for name, value in route.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            self._serve("GET")

        def do_POST(self) -> None:
            self._serve("POST")

    return Handler


def with_fake_tavily(settings: Settings, web: FakeWeb, hits: list[dict] | None = None) -> Settings:
    """Settings whose web search is a fake Tavily on `web`, answering `hits` (Tavily's result format: title,
    url, content). Without hits it answers nothing until `tavily_answers` sets them."""
    if hits is not None:
        tavily_answers(web, hits)
    return replace(settings, tavily_api_key="tvly-test-key", tavily_url=web.base_url + "/search")


def tavily_answers(web: FakeWeb, hits: list[dict]) -> None:
    web.add("/search", json.dumps({"results": hits}), content_type="application/json")


@pytest.fixture
def fake_web() -> Iterator[FakeWeb]:
    web = FakeWeb()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _web_handler(web))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    web.base_url = f"http://127.0.0.1:{server.server_port}"
    yield web
    server.shutdown()
