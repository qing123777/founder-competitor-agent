# AVeriTeC benchmark lane

AVeriTeC is this project's established external benchmark for **web-evidence retrieval and evidence-grounded
verdicts**. The custom pricing golden set remains the end-to-end product benchmark: AVeriTeC does not cover
competitor selection, unit-price extraction, archived-price replacement or the founder checkpoint.

The official dataset has 4,568 real-world claims from 50 fact-checking organisations. Its native labels are
`Supported`, `Refuted`, `Not Enough Evidence` and `Conflicting Evidence/Cherrypicking`. Do not relabel the
dataset into the product's five labels: `company-claimed` and `outdated` have no equivalent, while `Refuted`
is an evaluator rejection rather than a stored product label.

Sources of record:

- <https://fever.ai/dataset/averitec.html>
- <https://github.com/MichSchli/AVeriTeC>
- <https://aclanthology.org/2024.fever-1.1/>

The data and baseline are CC BY-NC 4.0. Attribute the authors and do not use this integration to claim an
official result unless the native prediction file has been run through the official evaluator.

## Files and data

Download the official development JSON and the updated frozen knowledge store from the official dataset page.
Keep both outside Git: the development file and corpus are third-party benchmark inputs, not project source.
Record their download URL, revision/date and checksum with each result.

The checked-in `averitec_*_sample.json` files are tiny invented schema fixtures. They are not AVeriTeC cases
and their perfect score is not a baseline.

## Transparent local diagnostics

```sh
uv run python scripts/evaluate_averitec.py /path/to/dev.json /path/to/predictions.json
```

This validates a complete native JSON-array prediction file and reports native verdict accuracy, per-verdict
precision/recall/F1, Macro-F1 and exact source-URL Recall@K. Exact URL recall is intentionally simple and
auditable, but it gives no credit when equivalent evidence comes from a different URL.

The command deliberately does **not** report the official AVeriTeC score. That metric uses semantic matching
between predicted and reference question-answer evidence. Run the native file through the official scorer:

```sh
python /path/to/AVeriTeC/eval.py --predictions /path/to/predictions.json --references /path/to/dev.json
```

Use the official score as the benchmark result of record; report the local diagnostics alongside it for
failure analysis.

## Implementation sequence

1. Iterate on a fixed, label-stratified 100-case subset of the public development split.
2. Add a system adapter that reads only the frozen knowledge store and emits native `questions`, `answers`,
   `label` and optional `justification`. Never use the reference questions or label during prediction.
3. Run all 500 public development cases for the reported result.
4. Report model/provider, configuration, dataset checksum, knowledge-store revision, runtime and model calls.
5. Keep AVeriTeC results separate from the custom pricing-set metrics.

No real system baseline has been run yet.
