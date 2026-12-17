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

The exact sources used by this project are pinned in `evaluation/averitec/sources.json`. Prepare and validate
the 500-case development JSON and reproduce the checked-in balanced 100-case iteration manifest with:

```sh
uv run python scripts/prepare_averitec.py --check
```

The manifest contains 25 deterministic cases per native verdict. Selection hashes the fixed seed and claim ID,
so it is reproducible and independent of input ordering. It stores only claim IDs; aggregate stratum counts
document the balanced selection without putting gold labels in the operational manifest. It also pins the
frozen knowledge-store revision and archive SHA-256, which the machine-readable result envelope carries as
`corpus_revision` and `corpus_sha256`.

The frozen development knowledge store is an 11.5 GB archive, so it is not fetched implicitly. Download the
pinned revision when a four-way verifier is ready:

```sh
hf download chenxwh/AVeriTeC \
  data_store/knowledge_store/dev_knowledge_store.zip \
  --revision 2ca9dee23a2a6fa64c5bd918e0cd28ed0aa09031 \
  --local-dir evaluation/external/averitec-store
```

Verify its SHA-256 against `evaluation/averitec/sources.json` before extracting it.

The checked-in `averitec_*_sample.json` files are tiny invented schema fixtures. They are not AVeriTeC cases
and their perfect score is not a baseline.

## Transparent local diagnostics

```sh
uv run python scripts/evaluate_averitec.py /path/to/dev.json /path/to/predictions.json \
  --manifest evaluation/averitec/dev-100-manifest.json \
  --json --model MODEL_ID --model-revision MODEL_REVISION
```

This validates a complete native JSON-array prediction file and reports native verdict accuracy, per-verdict
precision/recall/F1, Macro-F1 and exact source-URL Recall@K. Exact URL recall is intentionally simple and
auditable, but it gives no credit when equivalent evidence comes from a different URL.
The JSON form uses the shared attributable result envelope and applies the IDs-only manifest in its exact order.
Because the official prediction format contains no claim IDs, prediction rows are bound positionally. With a
manifest, supply either the full-split native file in the original reference order or a subset file containing
exactly the manifest cases in manifest order; other lengths are refused.

The command deliberately does **not** report the official AVeriTeC score. That metric uses semantic matching
between predicted and reference question-answer evidence. Run the native file through the official scorer:

```sh
python /path/to/AVeriTeC/eval.py --predictions /path/to/predictions.json --references /path/to/dev.json
```

Use the official score as the benchmark result of record; report the local diagnostics alongside it for
failure analysis.

## Implementation sequence

1. Iterate on a fixed, label-stratified 100-case subset of the public development split.
2. Implement a verifier behind `AVeriTeCVerifier`. `AVeriTeCSystemAdapter` gives it only the claim ID, claim
   text and documents returned by `FrozenKnowledgeStore`; the gold label, questions, answers and URLs stay
   hidden. The adapter rejects citations to URLs outside that frozen corpus and emits the native prediction
   format for the official scorer.
3. Run all 500 public development cases for the reported result.
4. Report model/provider, configuration, dataset checksum, knowledge-store revision, runtime and model calls.
5. Keep AVeriTeC results separate from the custom pricing-set metrics.

No real system baseline has been run yet.

### Why the pricing evaluator is not wired in directly

`pricing_agent.evaluator.support_check` answers a narrower question: whether one quoted passage appears on a
saved page and entails one already-extracted pricing claim. It is a binary support check. AVeriTeC requires
retrieving evidence across a corpus and choosing among four verdicts, including `Refuted` and conflicting
evidence. Calling the existing function and renaming its result would not be a valid benchmark integration.

The injected verifier boundary is therefore intentional. A later implementation may reuse the NLI support
primitive inside a real multi-document verifier, but that verifier must itself retrieve evidence, construct
native QA evidence and implement all four verdicts. Until then, the adapter and fixtures prove only the
data-leakage, frozen-corpus and output-format seams—not benchmark performance.
