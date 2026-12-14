"""Bounded parallel work across the competitors in one confirmed run."""

from __future__ import annotations

import threading
from typing import Any, cast

from pricing_agent import usage
from pricing_agent.limits import TOOL_CALL_LIMIT, RunBudget, RunLimits
from pricing_agent.runs import Competitor, RunService


class _Meter:
    def add(self, *_: Any, **__: Any) -> None:
        pass


def test_confirmed_competitors_start_together_and_keep_the_runs_usage_context() -> None:
    service = object.__new__(RunService)
    service.max_competitor_workers = 2
    service._founders_answers = lambda _run_id: "\nfounder answer"  # type: ignore[method-assign]
    both_started = threading.Barrier(2)
    seen: list[tuple[str, int, str, bool]] = []
    lock = threading.Lock()
    meter = _Meter()

    def search(
        _run_id: str,
        competitor: Competitor,
        _budget: RunBudget,
        part: int,
        known: str,
        _steps: object,
    ) -> None:
        with lock:
            seen.append((competitor.name or "", part, known, usage.current() is meter))
        both_started.wait(2)

    service._search_and_check = search  # type: ignore[method-assign]
    competitors = [
        Competitor("https://one.example/pricing", "One"),
        Competitor("https://two.example", "Two"),
    ]

    with usage.counting(meter):
        service._search_competitors(
            "run", competitors, RunBudget(RunLimits(max_tool_calls=9)), "product", cast(Any, object())
        )

    # The barrier proves both tasks started before either could finish; a sequential implementation times out.
    assert sorted(seen) == [
        ("One", 0, "product\nfounder answer", True),
        ("Two", 1, "product\nfounder answer", True),
    ]


def test_parallel_competitor_budgets_split_all_remaining_calls_fairly() -> None:
    run = RunBudget(RunLimits(max_tool_calls=10), spent_tool_calls=2)
    shares = run.split(3)

    # Eight remaining calls become 3, 3 and 2 fixed slots; together they never overbook the run.
    assert [share._share for share in shares] == [3, 3, 2]
    assert sum(share._share for share in shares) == 8


def test_a_zero_call_parallel_share_stops_before_the_competitor_is_read() -> None:
    first, skipped = RunBudget(RunLimits(max_tool_calls=1)).split(2)

    assert first.limit_reached() is None
    assert skipped.limit_reached() == TOOL_CALL_LIMIT
