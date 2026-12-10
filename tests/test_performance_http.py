from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from pricing_agent.evaluation_http import EvaluationRunError
from pricing_agent.performance_http import DeployedRunProfiler


class FakeAPI:
    def __init__(self, runs: list[dict[str, Any]]) -> None:
        self.runs = iter(runs)
        self.posted: Mapping[str, object] | None = None

    def request(self, method: str, path: str, body: Mapping[str, object] | None = None) -> dict[str, Any]:
        if method == "POST":
            self.posted = body
            return {"id": "run-1"}
        assert path == "/api/runs/run-1"
        return next(self.runs)


def _clock(*values: float):
    times = iter(values)
    return lambda: next(times)


def test_profiles_first_claim_completion_usage_and_switches() -> None:
    api = FakeAPI(
        [
            {"status": "running", "claims": [], "pending_question": None},
            {"status": "running", "claims": [{"id": "c1"}], "pending_question": None},
            {
                "status": "done",
                "claims": [{"id": "c1"}, {"id": "c2"}],
                "started_at": "2026-12-10T00:00:00+00:00",
                "finished_at": "2026-12-10T00:00:09+00:00",
                "records": {"run_seconds": 9},
                "usage": {"models": [{"name": "free-model", "calls": 4}]},
                "provider_switches": [{"provider": "fallback"}],
            },
        ]
    )
    profiler = DeployedRunProfiler(api, poll_seconds=0, clock=_clock(10, 11, 14, 19), sleep=lambda _: None)

    profile = profiler.run(product_description="AI support agent", pricing_url="https://example.test/pricing")

    assert api.posted == {
        "product_description": "AI support agent",
        "competitor_url": "https://example.test/pricing",
    }
    assert profile.wall_seconds == 9
    assert profile.first_claim_seconds == 4
    assert profile.polls == 3
    assert profile.claim_count == 2
    assert profile.records == {"run_seconds": 9}
    assert profile.provider_switches == ({"provider": "fallback"},)


def test_profiler_never_answers_a_direction_question() -> None:
    api = FakeAPI([{"status": "running", "pending_question": {"id": 7}, "claims": []}])
    profiler = DeployedRunProfiler(api, poll_seconds=0, clock=_clock(0, 1), sleep=lambda _: None)

    with pytest.raises(EvaluationRunError, match="will not answer for the founder"):
        profiler.run(product_description="AI support agent", pricing_url="https://example.test/pricing")
