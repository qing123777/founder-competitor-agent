"""Measure one deployed search-and-evaluation run through the browser-facing API."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from pricing_agent.evaluation_http import EvaluationRunError

RUNNING = {"proposing", "running"}
TERMINAL = {"done", "failed"}


class RunAPI(Protocol):
    def request(self, method: str, path: str, body: Mapping[str, object] | None = None) -> dict[str, Any]: ...


@dataclass(frozen=True)
class RunProfile:
    """Timing and usage observed from one public-API run."""

    run_id: str
    status: str
    wall_seconds: float
    first_claim_seconds: float | None
    polls: int
    claim_count: int
    started_at: str | None
    finished_at: str | None
    error: str | None
    records: Mapping[str, object]
    usage: Mapping[str, object]
    provider_switches: tuple[Mapping[str, object], ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "wall_seconds": round(self.wall_seconds, 3),
            "first_claim_seconds": (
                round(self.first_claim_seconds, 3) if self.first_claim_seconds is not None else None
            ),
            "polls": self.polls,
            "claim_count": self.claim_count,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error": self.error,
            "records": dict(self.records),
            "usage": dict(self.usage),
            "provider_switches": [dict(switch) for switch in self.provider_switches],
        }


@dataclass
class DeployedRunProfiler:
    """Drive one founder-chosen pricing URL and retain only performance metadata."""

    api: RunAPI
    poll_seconds: float = 1.0
    timeout_seconds: float = 900.0
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        if self.poll_seconds < 0 or self.timeout_seconds <= 0:
            raise ValueError("poll_seconds must be non-negative and timeout_seconds must be positive")

    def run(self, *, product_description: str, pricing_url: str) -> RunProfile:
        """Measure the search/evaluator phase; the supplied URL is the founder's existing choice."""
        if not product_description.strip() or not pricing_url.strip():
            raise ValueError("product_description and pricing_url are required")
        started = self.clock()
        created = self.api.request(
            "POST",
            "/api/runs",
            {"product_description": product_description, "competitor_url": pricing_url},
        )
        run_id = str(created.get("id") or "")
        if not run_id:
            raise EvaluationRunError("the app did not return a run id")
        first_claim: float | None = None
        polls = 0
        while True:
            run = self.api.request("GET", f"/api/runs/{run_id}")
            polls += 1
            now = self.clock()
            if run.get("pending_question"):
                raise EvaluationRunError(
                    "the agent asked a direction question; the profiler will not answer for the founder"
                )
            claims = run.get("claims")
            if first_claim is None and isinstance(claims, list) and claims:
                first_claim = now - started
            status = str(run.get("status") or "")
            if status in TERMINAL:
                return _profile(run_id, run, started, now, first_claim, polls)
            if status not in RUNNING:
                raise EvaluationRunError(f"unexpected run status {status!r}")
            if now - started >= self.timeout_seconds:
                raise EvaluationRunError(f"run {run_id} did not finish within {self.timeout_seconds:g}s")
            self.sleep(self.poll_seconds)


def _profile(
    run_id: str,
    run: Mapping[str, object],
    started: float,
    finished: float,
    first_claim: float | None,
    polls: int,
) -> RunProfile:
    claims = run.get("claims")
    records = run.get("records")
    usage = run.get("usage")
    raw_switches = run.get("provider_switches")
    switches = (
        tuple(switch for switch in raw_switches if isinstance(switch, dict))
        if isinstance(raw_switches, list)
        else ()
    )
    return RunProfile(
        run_id=run_id,
        status=str(run.get("status") or ""),
        wall_seconds=finished - started,
        first_claim_seconds=first_claim,
        polls=polls,
        claim_count=len(claims) if isinstance(claims, list) else 0,
        started_at=str(run["started_at"]) if run.get("started_at") else None,
        finished_at=str(run["finished_at"]) if run.get("finished_at") else None,
        error=str(run["error"]) if run.get("error") else None,
        records=records if isinstance(records, dict) else {},
        usage=usage if isinstance(usage, dict) else {},
        provider_switches=switches,
    )
