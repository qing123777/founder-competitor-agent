from __future__ import annotations

import json

import httpx
import pytest

from pricing_agent import benchmark_llm
from pricing_agent.benchmark_llm import HostedJSONModel
from pricing_agent.providers import LLMConfig


def test_reasoning_reply_cut_off_before_its_answer_falls_back_and_says_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        if body["model"] == "reasoner":
            # What NVIDIA's reasoning model returned at 1024 tokens on long evidence (2026-12-17).
            message = {"role": "assistant", "content": None, "reasoning_content": "Let me think..."}
            return httpx.Response(200, json={"choices": [{"message": message, "finish_reason": "length"}]})
        message = {"role": "assistant", "content": '{"label":"NEI"}'}
        return httpx.Response(200, json={"choices": [{"message": message, "finish_reason": "stop"}]})

    monkeypatch.setattr(benchmark_llm, "_shared_inner", lambda _verify: httpx.MockTransport(handler))
    model = HostedJSONModel(
        [
            LLMConfig("https://one.test/v1", "k1", "reasoner", "First"),
            LLMConfig("https://two.test/v1", "k2", "plain", "Second"),
        ],
        max_requests=2,
    )

    assert model.ask("system", "user") == {"label": "NEI"}
    assert [body["max_tokens"] for body in sent] == [4096, 4096]
    assert model.models_used == ["reasoner", "plain"]
