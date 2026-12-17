# Deadline plan handoff

Use this file as the current execution order. The broader benchmark harnesses remain available, but the deadline
evaluation is intentionally small so the team can move to optimization quickly.

## Current state

- PR #83 is merged. It contains the approved pricing gold set, four external benchmark harnesses, updated
  diagrams and the first safe concurrency improvement; `main` CI passed.
- The earlier pricing answers are a pre-change diagnostic reconstructed from the approved review. The six trap
  fixtures remain offline regression controls.
- No external fixture result is a live system score.
- Fin-Fact and BrowseComp-Plus have bounded model runners, adapters and scorers. The execution package and
  benchmark questions are in `docs/evaluation-package.md`.

Round 1 started on 2026-12-17. The pre-change diagnostic and offline controls were scored in
`docs/evaluation-findings/round1-prechange.md`. The reduced runners are now wired and the pinned Fin-Fact
22-case manifest is prepared locally. Live calls are waiting on a model key or approved evaluation deployment;
BrowseComp-Plus additionally needs its fixed corpus prepared locally.

## Minimal baseline

Run only:

1. 22 Fin-Fact cases: 15 text cases, 4 image-only abstentions and 3 no-evidence abstentions; and
2. 10 deterministic BrowseComp-Plus fixed-corpus cases, with its runner capped at 8 model turns per case.

Do not rerun the Callin, Chatfuel or Tidio pages automatically while their current terms prohibit scraping or
crawling. Keep their earlier outputs as historical diagnostics only.

This is 35 inference cases plus 6 offline controls, with a planned ceiling of about 255 model calls. Treat every
result as a small diagnostic. Save raw outputs and report exact counts and failures.

Defer AVeriTeC and FinDER until after the deadline. Their harnesses stay tested and documented; they are deferred
because corpus preparation and model/judge calls add substantial time without improving the immediate
optimization loop enough to justify the cost.

## Then optimize

1. **Correctness:** pricing recall, billing period, unit-price extraction, and abstention boundaries.
2. **Retrieval and latency:** evidence ranking, citations, blocked pages, and measured serialization.
3. **Final rerun:** freeze configuration and run the same minimal set once. Stop after two rounds unless a
   fabricated price, broken citation or regression appears.

The detailed commands, reporting rules and stop conditions are in `docs/evaluation-optimization-plan.md`.

## Human finish line

The team approves the result wording, times the manual comparison, records the demo, approves and merges the PR,
and submits on Devpost. Do not wait for AVeriTeC or FinDER to complete these submission tasks.
