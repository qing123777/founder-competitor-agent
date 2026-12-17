# Runtime latency optimization round 2A

## Scope

This round changes only the evaluator-dispatch construction-lock scope in
`src/pricing_agent/agent.py:_spawn_evaluator`. It does not change provider pacing, evaluator limits, service
clients, database behavior, result ordering, or any evaluation/search policy.

## Structural before and after

Before this change, `_spawn_evaluator` acquired the process-wide `_spawn_lock` and retained it while polling
`active_count()` every 50 ms for an evaluator slot. `_read_with_a_reader` uses the same lock to construct a
Hermes page-reader agent. A full evaluator pool could therefore stop unrelated page-reader construction even
though the reader did not need an evaluator slot yet.

After this change, each loop iteration:

1. acquires `_spawn_lock`;
2. checks `active_count()` against `LLMPace.max_evaluators`;
3. dispatches the evaluator inside that same critical section when capacity exists; or
4. releases `_spawn_lock` before checking the run deadline and sleeping 50 ms.

Keeping the capacity check and `delegate_task` dispatch in one critical section preserves the existing
application-level evaluator cap under competing spawners. Retaining `_spawn_lock` during `delegate_task`
preserves Hermes' requirement that child-agent construction be serialized. Only the capacity-wait sleep was
moved outside the lock.

## Regression evidence

Two focused tests in `tests/test_llm_pace.py` cover the boundary:

- `test_waiting_for_an_evaluator_slot_releases_the_agent_construction_lock` holds reported evaluator capacity
  full, verifies no evaluator dispatch occurs, verifies an unrelated construction section can acquire
  `_spawn_lock`, then opens capacity and verifies dispatch completes.
- `test_evaluator_dispatch_keeps_hermes_agent_builds_serialized` starts two competing spawners and verifies
  their `delegate_task` construction sections never overlap.

The pre-existing integration test `test_no_more_evaluator_agents_run_at_once_than_the_cap` remains the
end-to-end cap check. It requires local PostgreSQL binaries and could not run in this environment; the new
focused tests do not require PostgreSQL.

## Result claim

This is evidence that one unnecessary lock dependency was removed while the construction and cap invariants
remain covered. It is **not evidence of a live latency improvement**. A deployed before/after trace with
evaluator queue time, reader construction time, and p50/p95 run latency is still required before quantifying
impact.
