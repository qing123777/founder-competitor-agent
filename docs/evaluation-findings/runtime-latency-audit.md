# Runtime latency and throughput audit

## Conclusion

The runtime is **partly optimized, not fully optimized**. Independent competitors already run concurrently,
claims are handed to background evaluator agents while the main agent continues, batched page/search tools may
run concurrently, model connections are pooled, and a process-wide provider limiter prevents quota collapse.
The browser can still look sequential because model admission is globally paced, evaluator capacity applies
across every run, page fetch and the first main-agent turn are serial within each competitor, and the main
agent is deliberately backpressured when all evaluator slots are occupied.

No deployed trace was captured for this audit. The repository records totals and event timestamps, but not
enough stage timings to attribute current wall time. Therefore this is a code-path audit, not a latency
benchmark.

## Implemented safe lock-scope change

`agent._spawn_evaluator` now keeps the evaluator capacity check and `delegate_task` dispatch together under
`_spawn_lock`, but releases that lock before its 50 ms capacity retry wait. This preserves the process-wide
evaluator cap and Hermes' construction serialization while allowing unrelated page-reader or agent construction
to proceed when the evaluator pool is full.

Two focused concurrency regressions provide structural evidence: one holds evaluator capacity full and proves an
unrelated construction lock acquisition completes before evaluator dispatch; the other starts two evaluator
spawns and proves their dispatch/build sections never overlap. This removes the avoidable lock convoy identified
below. It is not a measured latency or throughput improvement: deployed before/after traces are still required.

## Current execution path

1. `RunService._search_competitors` in `src/pricing_agent/runs.py` divides the remaining tool-call budget and
   starts up to `max_competitor_workers` workers in a `ThreadPoolExecutor`. The configured default is three,
   matching the product's maximum confirmed competitors. `tests/test_competitor_parallelism.py` uses a
   barrier to prove two competitors start together and verifies usage context propagation.
2. Each worker enters `RunService._search_and_check_one`. It fetches and stores the initial page before
   invoking `find_and_check_claims`; this fetch-to-first-model sequence is serial for that competitor.
3. `agent._record_claim` stores one claim and immediately calls `agent._spawn_evaluator`.
   `delegate_task(..., background=True)` dispatches the evaluator in the background, so the main agent can
   continue. `_wait_for_evaluators` is only reached after the main conversation ends.
4. The system allows at most `LLMPace.max_evaluators` evaluator agents across the process. The default is
   three. When that cap is full, `_spawn_evaluator` waits before returning the `record_claim` tool result;
   this is intentional backpressure, but it pauses that main-agent tool batch.
5. After the initial main/evaluator phase finishes, `_search_and_check_one.cross_check` iterates eligible
   claims and search hits sequentially. A disagreement may start another main/evaluator phase. This phase
   depends on settled initial labels, so it cannot simply overlap the initial evaluation without changing
   semantics.

## What is already optimized

| Area | Evidence | Effect |
| --- | --- | --- |
| Competitor concurrency | `runs.py:RunService._search_competitors`; `settings.py:Settings.max_competitor_workers` | Up to three independent competitors run concurrently with fair fixed tool-call shares. |
| Main/evaluator overlap | `agent.py:_spawn_evaluator` uses background delegation | Claims can be checked while the main agent continues extracting later claims. The flow is not wholly sequential. |
| Evaluator bound | `llm_pace.py:LLMPace.max_evaluators`; `agent.py:_spawn_evaluator` | Protects provider and host capacity across all runs. Focused tests assert the cap. |
| Parallel tool batches | `agent.py:PARALLEL_SAFE` and `_ensure_hermes` | `search_web` and `read_page` calls emitted in one model turn may execute concurrently. `record_claim` remains serial because it mutates caps/deduplication state. |
| Duplicate page suppression | `runs.py:_search_and_check_one.read` | Within one competitor, canonical URLs share a per-address lock and saved `sources` entry, so parallel page readers fetch a URL once. |
| Smaller model contexts | `agent.py:_trim_hermes_prompts`, `_read_with_a_reader`, `_main_agent` | Removes unused Hermes/workspace/tool text and isolates extra pages in short reader conversations, avoiding repeated page payloads and prior HTTP 413 failures. |
| Provider pacing and retry | `llm_pace.py:_take_turn`, `PacedTransport.handle_request` | Sliding-window admission per provider address plus bounded `Retry-After` handling prevents known free-tier 429 failures. Tests cover proactive pacing, 429 retries, and evaluator completion. |
| Model HTTP pooling | `llm_pace.py:_shared_inner` | Reuses a process-wide `httpx.HTTPTransport` with keep-alive connections for model clients. |
| NLI warm-up | `app.py:start_run` starts `nli.wake` on a daemon thread | A sleeping hosted NLI service begins waking while earlier run work proceeds. |
| Safety under concurrency | `limits.py:RunBudget` and `CompetitorBudget` | Locks preserve the global deadline/tool budget and fixed fair competitor shares. |

## Remaining bottlenecks and risks

### 1. Measurements are too coarse to locate the bottleneck

Existing telemetry includes run active time, created/finished timestamps, timestamped progress rows, aggregate
model calls/tokens, aggregate tool/service calls, and provider switches. `performance_http.py` adds public-API
wall time and first-claim time, but profiles only a founder-supplied single pricing URL.

Missing measurements include:

- provider queue wait versus network/model response time;
- 429 cooldown time and retry count per completed run;
- page fetch, archive, search, NLI, and database time;
- evaluator queue, dispatch, first tool, and completion time;
- per-competitor start, first claim, and finish latency;
- active/queued main agents, readers, evaluators, and competitor workers;
- p50/p95/p99 latency, completed runs/minute, and error/rate-limit rates at each concurrency setting.

The progress timestamps can reconstruct part of a run, but not time spent waiting before an event. Usage
counts cannot distinguish slow providers from pace waits.

### 2. Evaluator capacity waiting held the global construction lock (fixed structurally)

Previously, `agent._spawn_evaluator` acquired `_spawn_lock` and then looped while `active_count()` was at the cap. The same
lock serializes page-reader agent construction in `_read_with_a_reader`. Consequently, a saturated evaluator
pool can prevent an unrelated `read_page` from constructing its reader, including across other runs. This is
a concrete avoidable serialization point.

The implementation now acquires `_spawn_lock`, checks capacity, dispatches if available, and otherwise releases it
before sleeping and retrying. The check and dispatch remain in one locked section so two spawners cannot overbook.

### 3. Provider pacing is safe but bursty and not fair

`llm_pace._take_turn` admits up to `requests_per_window` requests immediately, then makes waiters poll at up
to 500 ms intervals. The window is keyed by `host:port`, so every run/model/account using one endpoint shares
one bucket. This is conservative when credentials have separate quotas and can be inaccurate when one
account spans endpoint aliases. Waiting threads compete for the next slot without FIFO ordering, so a busy
run can delay another.

The 429 layer retries up to five times and may then hand the response to Hermes, which has its own retry and
fallback behavior. That improves resilience but can create long tails. Only warning logs expose these waits.

### 4. Cross-checking is serial within a competitor

`runs.py:_search_and_check_one.cross_check` processes claims and candidate hits in order. Search, fetch,
evidence comparison, and possible send-back are interdependent and share mutable state (`sources`, budgets,
send-back counts, and the current `reading` source). Blind parallelization would change which source wins,
consume budgets nondeterministically, and risk lower citation quality. This is a real bottleneck, but not a
safe first concurrency patch.

### 5. Live HTTP services do not consistently reuse connections

The model path pools connections, but `TavilySearch.search`, `HttpNLI.entailment`, currency retrieval, and
archive calls use module-level `httpx.get/post`. `PlainFetch` constructs a new client for robots.txt and a
new client for the page. TLS/DNS/connection setup can therefore be repeated during a run. Thread-safe,
bounded clients owned by these services would reduce setup latency without changing answers.

### 6. Database connections and writes are very granular

`Database.connect` opens a new Psycopg connection for each context. Usage counting, progress starts/ends,
claim events, sources, and labels each open transactions; `RunUsage.add` performs an upsert for every count.
Parallel competitors and evaluators amplify connection setup and lock traffic. This preserves live progress
and crash durability, but it may consume a material fraction of latency. No DB timing currently proves or
disproves it.

### 7. Caching is deliberately narrow

There is safe within-competitor page deduplication and persistent per-run exchange-rate caching. There is no
search cache, cross-competitor page cache, cross-run page cache, or NLI result cache. Avoiding broad caches is
correct for price freshness and source provenance. Exact duplicate work inside one run remains a possible
target, but any cache must include canonical URL/query, provider/retriever configuration, and freshness
rules, and must preserve service-count/provenance semantics.

### 8. Process-wide work admission is incomplete

Each run creates its own daemon thread and up to three competitor workers. Evaluators are globally capped and
model calls are paced, but main agents, page readers, run threads, and competitor thread pools have no global
admission limit. Under simultaneous visitors, queued model requests remain quota-safe while host threads,
database connections, and memory can still grow. This is principally a tail-latency and stability risk.

## Safe optimization round 2

Apply these in order and compare the same recorded cases/settings before and after.

1. **Add stage and queue telemetry without changing scheduling.** Use monotonic timers for provider admission
   wait, model response, evaluator queue/run, search/fetch/NLI/DB calls, and per-competitor milestones. Report
   aggregates per run and structured logs; avoid adding a synchronous database write for every timing sample.
   Extend the deployed profiler to confirmed three-competitor runs and report p50/p95 plus runs/minute.
2. **Narrow `_spawn_lock` around capacity check plus dispatch.** Never sleep while holding it. Keep a focused
   race test proving the evaluator cap and a test proving a reader can be constructed while the cap is full.
   This is the clearest safe code-level latency fix.
3. **Reuse bounded HTTP clients for fetch/search/NLI/archive services.** Preserve current timeouts, redirect
   policy, headers, provider switching, and thread safety. Measure cold and warm runs separately.
4. **Introduce a bounded Psycopg connection pool.** Preserve transaction boundaries and row locks. Size it
   against competitor/evaluator concurrency, expose pool wait time, and load-test before increasing worker
   counts. Do not batch away progress durability until measurements justify that tradeoff.
5. **Make provider wait observable, then add fair admission.** Record proactive wait and 429 cooldown
   separately. A FIFO/condition-based limiter can remove polling/herding and prevent run starvation while
   retaining the exact rolling-window cap. Keying by credential/account should occur only when quota scope is
   known; never log secrets.
6. **Add bounded global work admission.** Cap concurrent competitor/main-agent work across all runs and expose
   queued state. Start conservatively; the provider limiter should remain the final quota guard. This protects
   Render resources and tail latency rather than accelerating a single isolated run.
7. **Add only run-scoped, correctness-preserving caches.** Safe candidates are exact duplicate normalized
   search calls in one proposal/expansion and canonical page fetches in one run, using single-flight locks.
   Do not introduce cross-run pricing-page caching without an explicit freshness policy and visible read time.

## Changes to defer until quality evaluation

- Parallelizing `cross_check` across claims or hits.
- Removing the evaluator agent or its closing model turn.
- Increasing competitor/evaluator concurrency or the request window merely because more parallelism exists.
- Lowering retrieval depth, page-reader iterations, evaluator checks, or send-back work.
- Caching final answers, NLI decisions, or pricing pages across runs.

Those can reduce time, but they can also change evidence selection, citation precision/recall, ordering,
provider cost, or freshness. They should proceed only after the local gold set and BrowseComp-Plus diagnostic
show no material quality regression.
