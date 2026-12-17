# FinDER offline evaluation lane

FinDER evaluates retrieval-augmented question answering over financial 10-K filings. It is useful here as
an external stress test for ambiguous queries, evidence retrieval, grounded answers, and numerical
reasoning. It is **not** a direct benchmark of competitor discovery, pricing-page extraction, or product
ranking, so results must not be presented as end-to-end quality for this application.

## Provenance and use

- Paper: [FinDER, arXiv:2504.15800v3](https://arxiv.org/abs/2504.15800), CC BY 4.0.
- Dataset: [Linq-AI-Research/FinDER](https://huggingface.co/datasets/Linq-AI-Research/FinDER),
  revision `08542df332e2c92ade852db88d9ab2cc581b2e87`, CC BY-NC 4.0.
- The pinned parquet's Git LFS SHA-256 is
  `213395beb38a075dcc7b23f8e213ccbd2768df0f5c615479c33e10ce8cc267f1` and the split contains 5,703 rows.
- The license is non-commercial. Confirm that the hackathon/evaluation use is permitted and retain
  attribution. Full machine-readable provenance is in `evaluation/finder/sources.json`.

The scripts never download FinDER. Obtain the dataset from its maintainers, accept any applicable terms,
and export the official parquet to a local JSON array or JSONL file without changing these fields:
`_id`, `text`, `reasoning`, `category`, `references`, `answer`, and `type`.

## Deterministic preparation

The paper evaluates a representative 10% subset but does not publish its IDs. This repository defines a
reproducible 570-case subset: proportional allocation across category × qualitative/quantitative strata,
then SHA-256 ranking with a fixed seed. It is a local protocol, not the paper authors' unpublished sample.

```powershell
python scripts/prepare_finder.py --dataset evaluation/external/finder.jsonl
python scripts/prepare_finder.py --dataset evaluation/external/finder.jsonl --check
```

Preparation records the local export hash and refuses unexpected row counts or overwrites. Keep the
licensed dataset and 10-K corpus out of git.

## Leakage-safe system boundary

`FinDERSystemAdapter` gives the system only `(_id, text)` plus a separately frozen retrieval corpus. It
does not expose the gold answer, references, category, reasoning flag, or task type. The corpus must come
from the independently acquired/pinned 10-K documents; constructing it from each row's `references`
would reveal the gold evidence and invalidate retrieval evaluation. Returned document IDs are checked
against that corpus.

FinDER publishes only one `train` split. Treat this as evaluation-only: do not tune prompts, retrieval,
models, or thresholds against the selected cases. If any FinDER content was used in development, disclose
contamination and create a fresh held-out protocol.

## Metrics and offline scoring

The paper's native metrics are RAGAS Context Recall, Context Precision, Answer Correctness, and
Faithfulness. They are LLM-judge metrics, not deterministic formulas. This lane does not call a judge or
network service. It aggregates per-case RAGAS results only when a recorded 0–1 score file is explicitly
provided:

```powershell
python scripts/evaluate_finder.py references.json predictions.json `
  --manifest evaluation/finder/train-570-manifest.json `
  --judge-scores ragas-scores.json `
  --model MODEL_ID --model-revision MODEL_REVISION `
  --corpus-revision CORPUS_REVISION --corpus-sha256 CORPUS_SHA256
```

`ragas-scores.json` is an object with `metadata` and `scores`. Metadata must name the RAGAS version, judge
provider/model/revision, prompt revision, temperature, retrieval depth, and creation time. Bare score rows are
rejected because their native metrics would not be comparable. Prediction and judge files may contain the full
recorded run: when `--manifest` is supplied, the evaluator selects both in manifest order and still refuses a
missing selected ID or duplicate recorded ID. Output uses the shared attributable envelope.

The FinDER dataset does not ship the independently acquired 10-K retrieval corpus. The evaluator therefore
fails closed unless `--corpus-revision` and the 64-hex `--corpus-sha256` of the exact frozen corpus export are
supplied. Both are written into the result envelope; a dataset hash is not a substitute for the corpus hash.

Without `--judge-scores`, `native_metrics.computed` is false. The report still includes clearly labelled
diagnostics: normalized exact answer match, answer token F1, and exact-context Recall@1/5/10. These are
helpful regression signals but are **not** FinDER's published scores and are unsuitable for comparison
with the paper's leaderboard tables.

For comparable native scores, freeze and disclose the RAGAS version, judge model/version, judge prompt,
temperature, corpus revision, chunking, retrieval depth (the paper uses top 10), and all reranking and
generation settings. Save the per-case judge output, then aggregate it offline with this script.
