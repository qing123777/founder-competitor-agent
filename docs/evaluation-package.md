# Minimal evaluation package

This package is the deadline evaluation entry point. It covers deterministic controls, Fin-Fact verification,
and BrowseComp-Plus retrieval. It is a small diagnostic, not a representative accuracy study, and the tracks
must be reported separately.

The machine-readable package is `evaluation/minimal-v1.json`. Third-party datasets, decrypted queries, corpora,
model keys, raw outputs and prediction files stay under ignored `evaluation/external/` or `evaluation/results/`
locations as appropriate. Never commit decrypted BrowseComp-Plus questions or corpus text.

## 1. Offline controls

```sh
uv run python scripts/evaluate.py \
  evaluation/fixtures/golden.jsonl evaluation/fixtures/recorded_predictions.jsonl --json
```

These six synthetic controls validate the scorer and failure traps. They are not a live model score.

## 2. Fin-Fact: next benchmark

The checked-in 22-case manifest contains 15 text cases and seven abstention probes. It pins the source revision
and checksum without including labels.

```sh
uv run python scripts/run_finfact_evaluation.py \
  evaluation/external/finfact.json evaluation/finfact/deadline-22-manifest.json \
  evaluation/results/finfact-round1-predictions.json --max-calls 15

uv run python scripts/evaluate_finfact.py \
  evaluation/external/finfact.json evaluation/results/finfact-round1-predictions.json \
  --manifest evaluation/finfact/deadline-22-manifest.json --json
```

Answer only these benchmark questions:

1. What are accuracy and per-label precision/recall/F1 for true, false and NEI text cases?
2. Does the system abstain on every image-only and unavailable-evidence case?
3. Which errors are unsafe overclaims rather than conservative abstentions?
4. How many model calls and how much wall time did the run use?

## 3. BrowseComp-Plus: next benchmark

Prepare the official decrypted questions locally and build the complete fixed-corpus index. Do not construct a
per-query corpus from gold evidence.

```sh
uv run python scripts/prepare_browsecomp_plus.py \
  --source evaluation/external/browsecomp-plus-decrypted.jsonl \
  --manifest evaluation/external/browsecomp-plus-deadline-10-manifest.json --count 10

uv run python scripts/prepare_browsecomp_corpus.py \
  --source evaluation/external/browsecomp-plus-corpus.jsonl \
  --output evaluation/external/browsecomp-plus-corpus.sqlite \
  --revision b27b02bc3e45511b8b82a13e6f90ce761df726f6

uv run python scripts/run_browsecomp_evaluation.py \
  evaluation/external/browsecomp-plus-decrypted.jsonl \
  evaluation/external/browsecomp-plus-deadline-10-manifest.json \
  evaluation/external/browsecomp-plus-corpus.sqlite \
  evaluation/results/browsecomp-plus-round1-predictions.json \
  --max-turns 8 --max-calls 80

uv run python scripts/evaluate_browsecomp_plus.py \
  evaluation/external/browsecomp-plus-decrypted.jsonl \
  evaluation/results/browsecomp-plus-round1-predictions.json \
  --manifest evaluation/external/browsecomp-plus-deadline-10-manifest.json --json
```

Answer only these benchmark questions:

1. How often is the final answer correct on the fixed ten cases?
2. What are retrieval Recall@1/3/5 and citation precision/support?
3. How many search/model turns are used per case, and where does the eight-turn ceiling bind?
4. Are failures caused by retrieval, answer synthesis, unsupported citations or exhausted turn budget?

## Reporting gate

Save predictions and metadata before scoring. Report exact numerators and denominators, model/provider and
revision, dataset and corpus revisions, wall time, call counts and every failure. Do not combine track scores or
claim leaderboard performance from these small subsets.

The Callin, Chatfuel and Tidio live cases are excluded from new automated runs because their current terms
prohibit scraping/crawling. Their earlier reviewed outputs may be described only as historical diagnostics.
