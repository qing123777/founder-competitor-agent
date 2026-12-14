"""Limits: the run limits, enforced in code, not in prompts.

One `RunBudget` per run counts every tool call any agent of the run makes (the main agent and every evaluator
agent: Hermes' own iteration budget is per agent, so it cannot hold a per-run cap), keeps the run's deadline,
counts search rounds per claim, and lets each claim be sent back once. When a limit is reached the run
stops and returns what it has. Each competitor searches within its share of the tool calls (`share`), so the
first one cannot use them all.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

TIME_LIMIT = "Time limit reached"
TOOL_CALL_LIMIT = "Tool call limit reached"
SHARE_USED = "This competitor's share of the tool calls was used up"
ROUND_CAP = "Search round cap reached"


@dataclass(frozen=True)
class RunLimits:
    """Decided 2026-11-21, not measured yet: record them per run and tune them."""

    max_seconds: float = 600
    max_tool_calls: int = 100
    max_rounds_per_claim: int = 3
    max_direction_questions: int = 3
    # How long a question waits for the founder before the agent goes on without an answer. Untested number.
    max_question_wait_seconds: float = 300


class RunBudget:
    """What one run has used of its limits. Thread-safe: evaluator agents run on their own threads."""

    def __init__(
        self,
        limits: RunLimits,
        clock: Callable[[], float] = time.monotonic,
        *,
        spent_seconds: float = 0,
        spent_tool_calls: int = 0,
    ) -> None:
        """`spent_*` is what the run already used before this budget, such as while proposing competitors;
        the founder's time to confirm them is not counted."""
        self.limits = limits
        self._clock = clock
        self._started = clock() - spent_seconds
        self._lock = threading.Lock()
        self._tool_calls = spent_tool_calls
        self._rounds: dict[int, int] = {}
        self._sent_back: set[int] = set()
        self._waiting = 0  # questions waiting for the founder: the run's clock stands still meanwhile
        self._paused_at = 0.0
        self._stopped: str | None = None
        self._on_stop: list[Callable[[], None]] = []

    @property
    def tool_calls(self) -> int:
        return self._tool_calls

    def elapsed(self) -> float:
        with self._lock:
            now = self._paused_at if self._waiting else self._clock()
            return now - self._started

    def begin_wait(self) -> None:
        """A question waits for the founder: the founder's time is not the run's time, so the clock stops."""
        with self._lock:
            if self._waiting == 0:
                self._paused_at = self._clock()
            self._waiting += 1

    def end_wait(self) -> None:
        with self._lock:
            self._waiting -= 1
            if self._waiting == 0:
                self._started += self._clock() - self._paused_at

    def remaining(self) -> float:
        return max(0.0, self.limits.max_seconds - self.elapsed())

    @property
    def stopped_reason(self) -> str | None:
        """Why the run was stopped early, without stopping it now (a run that ended in time keeps None)."""
        return self._stopped

    def limit_reached(self) -> str | None:
        """The reason the run stopped early, or None while it may go on. Past the deadline, stops the run."""
        if self._stopped is None and self.elapsed() >= self.limits.max_seconds:
            self.stop(TIME_LIMIT)
        return self._stopped

    def stop(self, reason: str) -> None:
        """Stop the run (first reason wins) and tell everyone who asked to know."""
        with self._lock:
            if self._stopped is not None:
                return
            self._stopped = reason
            callbacks = list(self._on_stop)
        for callback in callbacks:
            callback()

    def on_stop(self, callback: Callable[[], None]) -> None:
        """Call `callback` once when the run stops early (at once if it already has)."""
        with self._lock:
            if self._stopped is None:
                self._on_stop.append(callback)
                return
        callback()

    def use_tool_call(self) -> str | None:
        """Count one tool call. Returns why it is refused, or None if it may run."""
        if reason := self.limit_reached():
            return reason
        with self._lock:
            if self._tool_calls < self.limits.max_tool_calls:
                self._tool_calls += 1
                return None
        self.stop(TOOL_CALL_LIMIT)
        return TOOL_CALL_LIMIT

    def use_round(self, claim_id: int) -> bool:
        """Count one search round for a claim. False once the claim has used its rounds."""
        with self._lock:
            used = self._rounds.get(claim_id, 0)
            if used >= self.limits.max_rounds_per_claim:
                return False
            self._rounds[claim_id] = used + 1
            return True

    def send_back(self, claim_id: int) -> bool:
        """Count the send-back of a claim: the evaluator agent returns it to the main agent. False when the
        claim was sent back already, so one claim goes back once at most; every claim has its own count."""
        with self._lock:
            if claim_id in self._sent_back:
                return False
            self._sent_back.add(claim_id)
            return True

    def rounds_used(self, claim_id: int) -> int:
        with self._lock:
            return self._rounds.get(claim_id, 0)

    def share(self, competitors_left: int) -> CompetitorBudget:
        """The budget of the next competitor: an equal share of the tool calls still left, among the
        `competitors_left` (rounded up). What one competitor leaves unused goes to the ones after it."""
        left = max(0, self.limits.max_tool_calls - self.tool_calls)
        return CompetitorBudget(self, -(-left // max(1, competitors_left)))

    def split(self, competitors: int) -> list[CompetitorBudget]:
        """Divide the remaining tool calls between competitors that start together.

        Unlike :meth:`share`, a concurrent search cannot safely lend an unused share to a competitor that
        has already started.  The fixed shares add up to exactly the remaining run budget, with at most one
        call's difference between competitors.  The run budget remains the final, thread-safe backstop.
        """
        if competitors < 1:
            return []
        left = max(0, self.limits.max_tool_calls - self.tool_calls)
        each, extra = divmod(left, competitors)
        return [CompetitorBudget(self, each + (position < extra)) for position in range(competitors)]


class CompetitorBudget(RunBudget):
    """One competitor's part of a run: the run's clock and limits, and a ceiling of its own on tool calls.
    When the share is used up only this competitor stops; when the run stops, so does this competitor.

    A subclass so the search code takes either; it keeps its own stop, rounds and send-backs (a claim belongs
    to one competitor) and hands the clock and the run's tool-call count (`tool_calls`) to the run."""

    def __init__(self, run: RunBudget, calls: int) -> None:
        super().__init__(run.limits)
        self.run = run
        self._share = calls
        self._used = 0
        # A concurrent split can legitimately leave a later competitor with no calls when fewer calls
        # remain than competitors. Stop it before it fetches a page: there is no tool budget with which to
        # inspect that page, and presenting the unreachable-page path as "Done" would hide the run limit.
        if calls <= 0:
            self.stop(TOOL_CALL_LIMIT)
        # Taking a slot of the share and counting it on the run happen together, so when the last calls of
        # both go at once (evaluator agents call on their own threads) the run's limit is the reason given.
        # Not `_lock`: stopping the run calls back into `stop`, which takes `_lock`.
        self._counting = threading.Lock()
        run.on_stop(lambda: self.stop(run.stopped_reason or TOOL_CALL_LIMIT))

    @property
    def tool_calls(self) -> int:
        return self.run.tool_calls

    def elapsed(self) -> float:
        return self.run.elapsed()

    def begin_wait(self) -> None:
        self.run.begin_wait()

    def end_wait(self) -> None:
        self.run.end_wait()

    def limit_reached(self) -> str | None:
        if reason := self.run.limit_reached():
            self.stop(reason)
        return self._stopped

    def use_tool_call(self) -> str | None:
        if reason := self.limit_reached():
            return reason
        with self._counting:
            if self._used < self._share:
                if (reason := self.run.use_tool_call()) is None:
                    self._used += 1
            elif self.run.tool_calls >= self.limits.max_tool_calls:
                reason = self.run.use_tool_call()  # refused: stops the run with its own limit
            else:
                reason = SHARE_USED
        if reason:
            self.stop(reason)
        return reason
