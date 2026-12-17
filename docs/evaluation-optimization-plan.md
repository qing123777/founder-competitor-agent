# Evaluation and optimization plan

Target: leave the repository submission-ready by 2026-12-17 without presenting fixtures, synthetic cases, or
recorded reconstructions as live-system benchmark results.

## Evidence tracks

| Track | Purpose | Reporting rule |
|---|---|---|
| Nine-case local gold set | End-to-end pricing behavior and the five required traps | Small pilot only; synthetic fixture controls stay separate |
| AVeriTeC | Evidence retrieval and claim verification | Name the fixed split and case count |
| FinDER | Financial retrieval and numeric grounding | Use an independently frozen corpus; do not expose gold evidence to the adapter |
| BrowseComp-Plus | Iterative fixed-corpus search and citations | Report only cases actually processed by the system |
| Fin-Fact | Verification and abstention | Report text cases separately from image-only and no-evidence abstention cases |

An evaluation adapter, fixture, or scorer passing its tests proves only that the harness works. A benchmark
score is publishable only after saved predictions from the configured system are scored.

## Parallel execution queue

### Phase 1: freeze the baselines and harnesses

- Finish the four external benchmark adapters, deterministic manifests, provenance records, tests, and usage
  documentation.
- Keep all benchmark downloads explicit and revision-pinned. Do not download data during tests.
- Validate the approved local gold set and preserve the reconstructed pilot as non-publishable diagnostic
  evidence.
- Merge the adapter work only after focused tests, Ruff, Pyright, and the existing evaluation tests pass.

### Phase 2: optimization round 1 — correctness

Use development cases only. Prioritize the weaknesses already visible in the local diagnostic:

1. verified-price recall;
2. monthly versus annual billing selection;
3. exact low/high unit-price extraction;
4. preserving zero fabricated prices and citation support.

Record the pre-change predictions, make the smallest general fix, rerun the same development cases, and add a
regression test. Do not tune prompts or parsers against held-out labels.

### Phase 3: optimization round 2 — retrieval and abstention

Use the development portions of AVeriTeC, BrowseComp-Plus, FinDER, and Fin-Fact to prioritize:

1. evidence discovery and ranking;
2. blocked-page and missing-evidence behavior;
3. supported citations;
4. the boundary between `verified` and `unknown`;
5. bounded parallelism, request latency, and provider throttling.

Change concurrency only with measurements and existing provider limits. Preserve deterministic result ordering and
per-task error reporting.

### Phase 4: final calibration

- Freeze model, prompts, retrieval settings, concurrency, and scoring rules.
- Run each untouched holdout once and save raw predictions, configuration, revision, date, failures, latency, and
  throughput.
- Report exact sample counts and bootstrap 95% confidence intervals where the sample is large enough.
- If quota prevents a planned run, report the completed subset rather than extrapolating.
- Update the evaluation summary, architecture/code map, review packet, and submission wording from the saved
  artifacts only.

## Stop conditions

Stop after two optimization rounds unless a final check finds a regression, fabricated price, citation integrity
failure, or broken benchmark harness. The nine-case pilot is too small to justify repeated tuning, and synthetic
variations must never increase its reported sample size.

## Human-only finish line

The team owns only the actions that require judgment or external accounts: approve the final result wording,
time the manual comparison, record the demo video, approve/merge protected pull requests, and submit on Devpost.
The former 20-row knowledge-base audit was retired with that feature and is not part of this plan.
