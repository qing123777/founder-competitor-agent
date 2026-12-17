# Minimal evaluation and optimization plan

Use the smallest evaluation that still covers the product's three main risks: incorrect pricing evidence,
weak search/citations, and unsafe verification. This is a deadline diagnostic, not a statistically representative
accuracy study.

## Run now

| Track | Cases | Calls | What it decides |
|---|---:|---:|---|
| Pricing pilot | 3 current real cases, plus 6 offline fixture controls | about 120–160 model calls for the 3 live runs | End-to-end prices, billing, unit prices, citations and failure traps |
| Fin-Fact minimal | 22: 5 text cases per label, all 4 image-only cases, 3 no-evidence cases | 15 verifier calls | Verification labels and safe abstention |
| BrowseComp-Plus minimal | 10 deterministic fixed-corpus cases | runner must cap at 8 model turns per case, at most 80 calls | Retrieval order, answer support and citations |

Baseline budget: **35 inference cases, 6 offline fixture controls and at most about 255 model calls**. Corpus
preparation and downloads are not included. Save raw predictions, revision, model, configuration, failures,
latency and call counts before scoring.

The Fin-Fact and BrowseComp-Plus adapters and scorers are ready, but their concrete model runners are not. Wire
only these two reduced runners before the baseline. Enforce the BrowseComp-Plus eight-turn cap in its runner;
do not treat the planning ceiling as enforced until that code and its test exist.

The three existing pricing answers remain the pre-change diagnostic. After PR #83 is deployed, run the same
three real cases once for the current-system baseline; do not rerun the six fixtures through the public demo.

Prepare the reduced external manifests with:

```sh
uv run python scripts/prepare_finfact.py --dataset /path/to/finfact.json \
  --manifest evaluation/finfact/deadline-22-manifest.json \
  --per-label 5 --image-only 4 --unavailable 3

uv run python scripts/prepare_browsecomp_plus.py \
  --source /path/to/browsecomp_plus_decrypted.jsonl \
  --manifest evaluation/browsecomp-plus/deadline-10-manifest.json --count 10
```

## Defer

- **AVeriTeC:** retain its tested 100-case harness, but defer the live run because its frozen corpus is about
  11.5 GB and its four-way verifier still needs wiring.
- **FinDER:** retain its tested harness, but defer the 570-case run and RAGAS judging because the independent
  10-K corpus and judge workload are the largest setup and call costs.

Do not publish fixture scores or imply that deferred benchmarks ran.

## Optimize after the baseline

### Round 1: correctness

Use the pricing and Fin-Fact failures to fix only:

1. verified-price recall;
2. monthly versus annual billing;
3. exact unit-price extraction; and
4. `verified` versus `unknown` or abstention.

Add a regression test for each fix, then rerun only the affected cases.

### Round 2: retrieval and speed

Use the BrowseComp-Plus and pricing traces to fix only:

1. evidence discovery and ranking;
2. supported citations and blocked-page behavior;
3. avoidable serialization or provider waiting; and
4. latency that can be improved without weakening evidence checks.

Measure before and after. Preserve bounded concurrency, deterministic ordering and individual error reporting.

## Final gate

Freeze the configuration and rerun the complete 35-case inference set once. Report exact case counts and
per-track metrics; do not calculate a combined score or confidence interval from this small sample. Stop after
two optimization rounds unless the final run finds a fabricated price, citation-integrity failure or regression.

The team only needs to approve the final wording, time the manual comparison, record the demo, approve/merge
protected pull requests and submit on Devpost.
