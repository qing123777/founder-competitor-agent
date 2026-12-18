"""Small, bounded OpenAI-compatible JSON client for live benchmark runners."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from pricing_agent.llm_pace import PacedTransport, _shared_inner  # pyright: ignore[reportPrivateUsage]
from pricing_agent.providers import LLMConfig

log = logging.getLogger(__name__)


class JSONModel(Protocol):
    def ask(self, system: str, user: str) -> Mapping[str, object]: ...


def parse_json_object(text: str) -> Mapping[str, object]:
    """Return the last complete JSON object in a reply, tolerating prose or code fences."""
    decoder = json.JSONDecoder()
    found: Mapping[str, object] | None = None
    for position, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[position:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            found = value
    if found is None:
        raise ValueError("model reply contained no JSON object")
    return found


@dataclass
class HostedJSONModel:
    """Try the configured free-provider chain within an explicit HTTP-request budget."""

    providers: Sequence[LLMConfig]
    max_requests: int
    timeout_seconds: float = 90.0
    # Reasoning models spend completion tokens on hidden reasoning before the answer. At 1024, NVIDIA's
    # nemotron-3.5-super used all of them on long Fin-Fact evidence and returned empty content with
    # finish_reason "length" (3 of 4 probed cases, 2026-12-17); its longest probe needed about 1,100.
    max_tokens: int = 4096
    temperature: float = 0.0
    requests: int = 0
    models_used: list[str] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def __post_init__(self) -> None:
        if not self.providers:
            raise ValueError("at least one model provider is required")
        if self.max_requests < 1:
            raise ValueError("max_requests must be positive")

    def _take_request(self) -> None:
        with self._lock:
            if self.requests >= self.max_requests:
                raise RuntimeError(f"model request budget of {self.max_requests} was exhausted")
            self.requests += 1

    def ask(self, system: str, user: str) -> Mapping[str, object]:
        errors: list[str] = []
        with httpx.Client(
            transport=PacedTransport(_shared_inner(True)), timeout=self.timeout_seconds
        ) as client:
            for provider in self.providers:
                self._take_request()
                self.models_used.append(provider.model)
                try:
                    response = client.post(
                        f"{provider.base_url.rstrip('/')}/chat/completions",
                        headers={"Authorization": f"Bearer {provider.api_key}"},
                        json={
                            "model": provider.model,
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": user},
                            ],
                            "temperature": self.temperature,
                            "max_tokens": self.max_tokens,
                        },
                    )
                    response.raise_for_status()
                    choice: Any = response.json()["choices"][0]
                    content: Any = choice["message"].get("content") or ""
                    if not content and choice.get("finish_reason") == "length":
                        raise ValueError("reply hit max_tokens before giving an answer")
                    return parse_json_object(str(content))
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                    errors.append(f"{provider.name}: {type(exc).__name__}")
                    log.warning("benchmark model %s failed with %s", provider.name, type(exc).__name__)
        raise RuntimeError("all configured benchmark models failed: " + ", ".join(errors))
