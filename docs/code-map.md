# Code map

Where things live, so you can open the right file first. Each module's first docstring line says what it is
for; this page adds the run's path through them, the tests, and the Hermes code we depend on.

## One run, in order

1. `app.py`: HTTP routes call `RunService` in `runs.py`.
2. `runs.py` `RunService.start` → `_propose`, which first asks the scope gate (`scope_gate.check`: one paced model call; outside scope ends the proposal before any search, a failed call goes on, ADR 0010) → `agent.find_competitors` (main agent proposes, `proposal.py`
   ranks web-search finds, keeping only companies that share the product's "does" tag; with none like it,
   the proposal's `note` says so, #46; a product the agent reads as clearly not an AI agent (`ai_agent`
   false) gets no candidates and the `OUTSIDE_SCOPE` note, and the page (`outside_scope`) offers only a new
   run; each of its tool calls streams as a step with no claim: Hermes' tool callbacks →
   `progress.ToolSteps`, captions from `progress.tool_caption`, #32; `web/src/ProposalSteps.tsx` shows them,
   folded above the proposal from its `proposed_at`). Stored alternatives are revealed entirely in the
   browser without a request. In production, `access_policy.PolicyFetcher` blocks domains in the human-reviewed
   terms registry before fixture, HTTP, robots, Scrapfly, or archive access. `_preflight_candidates` opens
   permitted candidate links concurrently without extracting claims; when fewer than three answer, one bounded `_expand_competitors_counted` pass
   finds up to ten more. Readable candidates are confirmable; failed candidates remain visible with their
   stored access reason and original link. The separate search-expansion action calls `RunService.expand_competitors`:
   one new web-and-model discovery pass adds up to ten candidates after deduplication by domain and name.
   It can run once, and does not read pricing pages or check claims. The founder confirms:
   `RunService.confirm` → `_execute`.
3. `_execute` → `_search_competitors` fans the confirmed list into bounded worker threads (up to
   `MAX_COMPETITOR_WORKERS`, default 3) → `_search_and_check` per competitor. `RunBudget.split` fixes a fair
   tool-call share for each worker before they start; the shared run deadline and the model request pacer
   still apply to all of them. Usage context is copied into every worker, and `_execute` waits for every
   future before setting the run's final status. Steps stream live like the proposal's, before any claim
   exists (#41): `_execute`'s `progress.ToolSteps` numbers tool calls across the run, and its
   `for_competitor(name)` gets that competitor's tool calls; its `step()` wraps what code does itself
   (opening the pricing page, reading it), and `competitor_done` says how the competitor's search ended.
   When policy forbids access, or no live or archived page can be read, the competitor stays in the result with an unknown-price claim,
   and its step card briefly apologizes and gives the stored access reason instead of saying `Done`.
   Every step and claim event carries its `competitor` (the confirmed name, or the page's host: claims store
   it as `claims.competitor`). `_search_and_check_one` holds the run's core as nested functions:
   `read` (fetch and save a page: `fetching.py`, `pages.py`), `record` (store a claim; `billing.py` marks a
   per-month figure from a page's yearly view as billed yearly), `hand` / `check`
   (evaluator agent: `evaluator.py` support check), `run_agents` (calls `agent.find_and_check_claims`),
   `cross_check` (`crosscheck.py`). Then `_settle`, `_evidence` and the labels (`labels.py`).
   A page the main agent opens with `read_page` goes to a page reader (`agent._read_with_a_reader`): a short
   Hermes conversation of its own (session `<main>-page-N`, `READER_PROMPT`, `record_claim` only) that records
   that page's claims. The main agent gets back only what was recorded and a one-line note (#37).
4. Direction questions: `agent._ask_founder` / `_relay_question` → `RunService._ask` → `_store_question`;
   the founder's answer comes in through `RunService.answer_question`.
5. Limits (`limits.py` `RunBudget`) wrap all of it; `llm_pace.py` keeps every model request under the
   provider's per-minute limit and caps evaluator agents running at once; `progress.py` writes the live
   events; `checkpoint.py` and `followup.py` run after the run ends. The name `checkpoint.py` is historical:
   competitor confirmation is now the human checkpoint, while this module serves review data, review-card
   answers and follow-ups. `checkpoint.review` adds `unit_prices`
   and their market price `ranges`
   (`unit_prices.py`, pure code over the labelled claims) and the review `cards` (`review_cards.py`: one per
   conflicting fact) to the review response. `checkpoint.answer_card` stores the founder's pick on the card's
   claims (`founder_pick`, a source id), or "not a real conflict" (`founder_dismissed`, ADR 0009); answers remain editable. `GET /review?currency=XXX` converts unit prices and ranges
   (`currency.py`: Frankfurter rates, stored once per run in `run_rates`); the matrix never converts.
   A follow-up shows the model the worked-out unit prices, and its price check accepts their amounts
   (`unit_prices.worked_out_amounts`). `POST /followups` takes the same `currency` as the review: the model
   also sees the converted figures, and their amounts are accepted too (#38); `no_price` reads an amount next
   to any currency code the founder can pick. `numbers.significant` keeps 6 significant digits in every figure
   code works out, so a price per token never rounds to 0.

Usage per run (#43): `usage.py` counts each run's model requests and tokens per model, tool calls per tool and
outside services into `run_usage`. The run rides in a context variable that `RunService._propose` / `_execute`
and `checkpoint.ask` (follow-ups) set; Hermes copies context variables into the threads it starts, and
`agent._converse` copies them into its own. Counted in: `llm_pace.PacedTransport` (each chat request, with the
`usage` its reply reports), the tool handlers `agent._ensure_hermes` and `followup._ensure_tools` register
(`usage.counted_tool`), `agent._spawn_evaluator` (`delegate_task`), `progress.CodeStep` (`open_page`,
`read_saved_page`), `SearchChain.search`, `RunService._fetch_page` / `_first_page`, `LiveFetcher` (Scrapfly),
`evaluator.support_check` (NLI, skipped when the value is word for word in the quote: ADR 0008) and `currency.Rates.for_run` (Frankfurter). `GET /api/runs/{id}` returns it as
`usage`; `web/src/RunUsage.tsx` shows it.

Run history (#33): `GET /api/runs` → `RunService.history` lists this browser's runs (the `sid` cookie), newest
first; `web/src/RunHistory.tsx` shows them beside the run page, and `App.tsx` gives each run a fresh `RunPage`.

Hosted demo (#16): `app.py` `start_run` first asks `visitor_limit.VisitorLimit.take` (runs per visitor a day,
off unless `RUNS_PER_VISITOR_PER_DAY` is set), then wakes the NLI service (`HttpNLI.wake`) in the background.
The NLI model runs apart from the app: `nli_server.py` (ONNX, no PyTorch; imports nothing from the app), built
by `nli.Dockerfile`. Locally: `uv run --no-project --with-requirements nli-requirements.txt python -P
src/pricing_agent/nli_server.py`, then `NLI_URL=http://127.0.0.1:8765`. Where the demo is hosted and how to
deploy a copy: `docs/deploy.md`.

`runs.py` is about 1,200 lines: search it for the method name above instead of reading it top to bottom.

## Tests

- `scripts/evaluate.py` runs the deterministic golden-set scorer through the adapter in
  `src/pricing_agent/evaluation.py`. The checked-in fixtures under `evaluation/fixtures/` are a schema/scorer
  smoke baseline, not a real-model result; `docs/evaluation.md` defines how real saved-page answers must be
  confirmed by a team member. `evaluation/drafts/local_gold_review.jsonl` and
  `docs/submission/golden-set-review.md` hold the approval-only first real set; annual and monthly claims can
  be selected separately through `target_billing`. `scripts/run_deployed_evaluation.py` and
  `evaluation_http.py` drive the normal
  deployed API to produce fresh predictions without a hidden visitor-limit bypass. The unconfirmed review
  queue is under `evaluation/drafts/`.
- External component diagnostics use separate gold-isolated adapters: `averitec.py`,
  `finder_evaluation.py`, `browsecomp_evaluation.py`, and `finfact_evaluation.py`. Their explicit preparation
  and scoring commands live under `scripts/`; pinned provenance and deterministic manifests live under
  `evaluation/<benchmark>/`. Checked-in synthetic samples validate only each harness, never the running system.
  See `docs/evaluation.md` and `docs/evaluation-optimization-plan.md` for reporting and holdout rules.
- Fakes and helpers are in `tests/conftest.py`: `fake_llm` (a scripted OpenAI-style server; build scripts with
  `tool_steps`, `tool_turns`, `main_and_evaluator` (its `reader=` scripts page readers; default
  `reader_records_nothing`; `is_page_reader_request` finds their requests), `record_claim_then_stop`),
  `fake_nli`, `pages` (saved
  fixture pages), `settings`, and the API helpers `start_run`, `propose`, `confirm`, `read_progress`.
- One test file per feature, named after it. List them with `ls tests`. For example: `test_run.py` (the main flow), `test_proposal.py`,
  `test_direction_questions.py`, `test_crosscheck.py`, `test_plan_includes.py`, `test_progress.py`, `test_proposal_progress.py`,
  `test_search_progress.py`, `test_checkpoint.py`, `test_limits.py`, `test_llm_pace.py`, `test_usage.py`, `test_run_providers.py`, `test_visitor_limit.py`, `test_nli_server.py`, `test_run_history.py`, `test_e2e.py`
  (Playwright), `test_text_fragments.py` (Playwright: the live page links from `web/src/citation.ts` match in
  Chromium).
- Frontend: each `web/src/X.tsx` has `X.test.tsx` beside it. The run page's live progress (#41) is
  `RunProgress.tsx` (the pipeline stage) over `pipeline.ts` (pure: where each fact slip is, each
  competitor's step, what each agent does now), with `AgentAvatar.tsx` and `useGlide.ts` (the slips' motion). `web/src/design-preview/` is the stub-data preview
  at `#/design-preview/<screen>`, useful for screenshots without a backend.

## Hermes

Hermes is fetched into `vendor/hermes-agent` by `scripts/fetch_hermes.py`. That folder is git-ignored, so Grep
from the repo root skips it, and a new worktree has no copy until you run the fetch script. To search it,
point Grep's `path` at a subfolder (`vendor/hermes-agent/agent`, `.../tools`); the whole folder is too big.

All our Hermes calls are in `src/pricing_agent/agent.py` (and `llm_chain.py` for the fallback list):

| We use | In Hermes | For |
|---|---|---|
| `AIAgent(fallback_model=..., status_callback=...)` | `run_agent.py` | The agents; the LLM fallback chain |
| `AIAgent(tool_start_callback=..., tool_complete_callback=...)` | `run_agent.py` | The main agent's live steps while it proposes (#32) and while it searches and checks (#41): called as `(call_id, name, args)` and `(call_id, name, args, result)`; `agent.ToolSink` writes this shape down, `progress.ToolSteps` implements it |
| `registry.register(...)` | `tools/registry.py` | Our tools: `record_claim`, `read_page`, `ask_founder`, ... |
| `delegate_task` | `tools/delegate_tool.py` | Spawning an evaluator agent |
| `has_live_for_session`, `interrupt_for_session` | `tools/async_delegation.py` | Waiting for and stopping evaluator agents |
| `_PARALLEL_SAFE_TOOLS` | `agent/tool_dispatch_helpers.py` | Letting our tools run in parallel |
| `try_activate_fallback` | `agent/chat_completion_helpers.py` | How Hermes switches to the next model |
| `build_keepalive_http_client` (rebound) | `agent/process_bootstrap.py` | Pacing every model request (`llm_pace.py`) |
| `active_count` | `tools/async_delegation.py` | Capping evaluator agents running at once |
