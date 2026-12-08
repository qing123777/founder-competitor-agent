"""LLM pace: keeps every model request of the process under a free provider's per-minute limit.

A free tier counts requests per account (OpenRouter's free models: 20 a minute), and every agent of every run
shares that account. So the pace is process-wide, one window per provider address: a request waits until
its provider's window has room. An HTTP 429 that still comes back (another client of the account, a provider
that counts differently) is waited out and sent again when the provider says how long to wait. A 429 that
says nothing, or asks for longer than `max_wait_seconds` in all (a used-up daily quota), is passed on to
Hermes, which retries a few times and then moves to the next provider in the chain.

`agent.py` installs `paced_client_builder` in place of Hermes' HTTP client builder, so the main agent, its
evaluator agents and their fallbacks all go through it. `max_evaluators` caps the evaluator agents that run
at once (`agent._spawn_evaluator`).
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from pricing_agent import usage

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class LLMPace:
    """Defaults suit OpenRouter's free tier, the slowest free provider we use (20 requests a minute)."""

    requests_per_window: int = 20
    window_seconds: float = 60
    max_evaluators: int = 3
    max_retries: int = 5  # times one request is sent again after HTTP 429
    max_wait_seconds: float = 120  # most one request waits out 429s; a longer cooldown goes to Hermes

    def __post_init__(self) -> None:
        if self.requests_per_window < 1 or self.max_evaluators < 1 or self.window_seconds <= 0:
            raise ValueError("The LLM pace needs at least 1 request per window and 1 evaluator agent.")


_pace = LLMPace()


def configure(pace: LLMPace) -> None:
    """Set the pace for the whole process (the app does this at start)."""
    global _pace
    _pace = pace


def current() -> LLMPace:
    return _pace


class _Window:
    """The requests sent to one provider in the last window, and any cooldown it asked for."""

    def __init__(self) -> None:
        self.sent: deque[float] = deque()
        self.blocked_until = 0.0


_windows: dict[str, _Window] = {}
_lock = threading.Lock()


def _take_turn(provider: str) -> None:
    """Wait until `provider` may get one more request, and count it."""
    while True:
        pace = _pace
        with _lock:
            window = _windows.setdefault(provider, _Window())
            now = time.monotonic()
            while window.sent and window.sent[0] <= now - pace.window_seconds:
                window.sent.popleft()
            start = window.blocked_until
            if len(window.sent) >= pace.requests_per_window:
                start = max(start, window.sent[0] + pace.window_seconds)
            if start <= now:
                window.sent.append(now)
                return
        time.sleep(min(start - now, 0.5))


def _cool_down(provider: str, seconds: float) -> None:
    with _lock:
        window = _windows.setdefault(provider, _Window())
        window.blocked_until = max(window.blocked_until, time.monotonic() + seconds)


def cooldown_seconds(headers: httpx.Headers) -> float | None:
    """How long the provider asks to wait: Retry-After (seconds or a date), else X-RateLimit-Reset (an epoch
    time; OpenRouter sends milliseconds). None when it says neither."""
    wait = None
    if value := headers.get("retry-after"):
        try:
            wait = float(value)
        except ValueError:
            try:
                wait = parsedate_to_datetime(value).timestamp() - time.time()
            except (TypeError, ValueError):
                pass
    elif value := headers.get("x-ratelimit-reset"):
        try:
            reset = float(value)
            wait = (reset / 1000 if reset > 1e11 else reset) - time.time()
        except ValueError:
            pass
    if wait is None or not math.isfinite(wait):
        return None
    return max(wait, 1.0)


class PacedTransport(httpx.BaseTransport):
    """Sends each request in its provider's turn, and waits out HTTP 429 before sending it again."""

    def __init__(self, inner: httpx.BaseTransport) -> None:
        self.inner = inner

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        provider = f"{request.url.host}:{request.url.port or ''}"
        # The run this request counts to (#43), read on the sending thread; no model: not a chat request.
        meter = usage.current()
        model = _chat_model(request) if meter is not None else None
        attempt, waited = 0, 0.0
        while True:
            _take_turn(provider)
            response = self.inner.handle_request(request)
            pace = _pace
            wait = cooldown_seconds(response.headers) if response.status_code == 429 else None
            if (
                response.status_code != 429
                or attempt >= pace.max_retries
                or wait is None
                or waited + wait > pace.max_wait_seconds
            ):
                return _metered(response, meter, model)
            response.read()
            response.close()
            if meter is not None and model is not None:
                meter.add(usage.MODEL, model)  # a request sent, refused for now: no tokens
            attempt, waited = attempt + 1, waited + wait
            log.warning("%s answered HTTP 429; waiting %.1fs, then retry %d", provider, wait, attempt)
            _cool_down(provider, wait)

    def close(self) -> None:
        pass  # the inner transport's connection pool is shared by every client


def _chat_model(request: httpx.Request) -> str | None:
    """The model a chat request asks for, or None for any other request (Hermes probes endpoints too)."""
    if request.method != "POST":
        return None
    try:
        body = json.loads(request.content)
    except (ValueError, httpx.RequestNotRead):
        return None
    if not isinstance(body, dict) or "messages" not in body:
        return None
    return str(body.get("model") or request.url.host)


def _metered(response: httpx.Response, meter: usage.Meter | None, model: str | None) -> httpx.Response:
    """The response, counting one request to the run once its body has been read: with the tokens its
    `usage` reports and the model it names (a reply that failed counts with no tokens)."""
    if meter is None or model is None:
        return response
    response.stream = _UsageStream(response.stream, response.headers, meter, model)
    return response


class _UsageStream(httpx.SyncByteStream):
    """Passes a reply through as it is read, and keeps a copy to read its usage from once it is closed. The
    copy is of the bytes as sent, so it is decoded first (a gzip reply), then read as server-sent events or
    as one JSON body, on one line or several."""

    MAX_BYTES = 8 << 20  # a longer reply is passed through but not read

    def __init__(self, inner: Any, headers: httpx.Headers, meter: usage.Meter, model: str) -> None:
        self.inner = inner
        self.headers = headers
        self.meter = meter
        self.model = model
        self.body: bytearray | None = bytearray()
        self.counted = False

    def __iter__(self) -> Iterator[bytes]:
        for chunk in self.inner:
            if self.body is not None and len(self.body) + len(chunk) <= self.MAX_BYTES:
                self.body += chunk
            else:
                self.body = None  # too long to read: counted with no tokens
            yield chunk

    def close(self) -> None:
        try:
            closer = getattr(self.inner, "close", None)
            if closer is not None:
                closer()
        finally:
            if not self.counted:
                self.counted = True
                model, tokens_in, tokens_out = _read_usage(self._decoded(), self.model)
                self.meter.add(usage.MODEL, model, 1, tokens_in, tokens_out)

    def _decoded(self) -> str:
        encoding = self.headers.get("content-encoding")
        if self.body is None:
            return ""
        try:
            raw = bytes(self.body)
            if encoding:  # httpx decodes it as it would for the caller
                raw = httpx.Response(200, headers={"content-encoding": encoding}, content=raw).content
            return raw.decode("utf-8", errors="replace")
        except (httpx.DecodingError, ValueError):
            return ""


def _read_usage(text: str, asked: str) -> tuple[str, int, int]:
    """The model that answered (the reply's `model`, else the one asked) and the last `usage`'s tokens."""
    events = [line.removeprefix("data:").strip() for line in text.splitlines() if line.startswith("data:")]
    model, tokens = asked, (0, 0)
    for event in events or [text]:
        try:
            body = json.loads(event)
        except ValueError:
            continue
        if not isinstance(body, dict):
            continue
        if isinstance(body.get("model"), str) and body["model"]:
            model = body["model"]
        found = body.get("usage")
        if isinstance(found, dict):
            tokens_in = found.get("prompt_tokens", found.get("input_tokens")) or 0
            tokens_out = found.get("completion_tokens", found.get("output_tokens")) or 0
            if isinstance(tokens_in, int) and isinstance(tokens_out, int):
                tokens = (tokens_in, tokens_out)
    return model, *tokens


_inner: dict[Any, httpx.HTTPTransport] = {}


def _shared_inner(verify: Any) -> httpx.HTTPTransport:
    key = verify if isinstance(verify, (bool, str)) else id(verify)
    with _lock:
        if key not in _inner:
            limits = httpx.Limits(max_keepalive_connections=50, max_connections=1000, keepalive_expiry=20.0)
            _inner[key] = httpx.HTTPTransport(verify=verify, limits=limits)
        return _inner[key]


ClientBuilder = Callable[..., Any]


def paced_client_builder(original: ClientBuilder) -> ClientBuilder:
    """Hermes' `build_keepalive_http_client`, with every sync client paced. Async clients (Hermes uses none
    for our agents) keep the original."""

    def build(base_url: str = "", *, async_mode: bool = False, verify: Any = True) -> Any:
        if async_mode:
            return original(base_url, async_mode=True, verify=verify)
        timeout = httpx.Timeout(connect=15.0, read=None, write=15.0, pool=10.0)  # read=None for streaming
        return httpx.Client(transport=PacedTransport(_shared_inner(verify)), timeout=timeout)

    return build
