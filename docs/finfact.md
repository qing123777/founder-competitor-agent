# Fin-Fact text-verification lane

Fin-Fact is used here as a **component diagnostic for evidence-conditioned financial claim verification**.
It does not cover competitor discovery, pricing extraction, citation rendering, the founder checkpoint, or
the end-to-end product workflow. The product-specific golden set remains the result of record for those tasks.

The pinned upstream snapshot contains 3,369 cases labelled `true`, `false`, or `NEI`. It is MIT-licensed and
is recorded, with its exact revision and checksum, in `evaluation/finfact/sources.json`.

Sources of record:

- <https://github.com/IIT-DM/Fin-Fact>
- <https://arxiv.org/abs/2309.08793>

## Scope and safety boundary

This project currently has a text-only verifier. The adapter supplies the claim and the dataset's textual
evidence sentences. It never supplies the native label, `justification`, or `sci_digest`; those are gold
fields. This is therefore evidence-conditioned verification, not evidence retrieval.

If textual evidence is absent but `image_data` is present, the adapter emits `abstain` without calling the
verifier. If neither text nor image evidence is present, it does the same. The image-only abstention rate is
reported separately from the no-evidence abstention rate. **No image is downloaded or interpreted, and no
result from this lane is a multimodal score.**

The upstream snapshot has four image-only cases and 100 cases with no evidence in either supported form. Most
cases contain both text and image metadata; they are scored from text only and receive no credit for image
understanding.

## Prepare a deterministic subset

The preparation script never downloads the dataset. Obtain `finfact.json` from the pinned revision yourself,
then pass its local path explicitly:

```sh
uv run python scripts/prepare_finfact.py \
  --dataset /path/to/finfact.json \
  --manifest evaluation/finfact/text-69-manifest.json
```

The script rejects any file whose SHA-256 or case count differs from the pinned metadata. The default manifest
contains 20 text-evidence cases per native label, all four image-only cases, and five deterministic no-evidence
probes. Selection is independent of source order: it sorts each stratum by
`SHA-256(seed + NUL + derived_case_id)`. Gold labels in the manifest exist only to audit stratification; the
system adapter does not expose them.

To reproduce and verify an existing manifest:

```sh
uv run python scripts/prepare_finfact.py \
  --dataset /path/to/finfact.json \
  --manifest evaluation/finfact/text-69-manifest.json \
  --check
```

Keep the third-party JSON and generated run artifacts outside Git.

Run the reduced manifest through the configured free-provider chain, with a hard 15-request ceiling:

```sh
uv run python scripts/run_finfact_evaluation.py \
  evaluation/external/finfact.json evaluation/external/finfact-deadline-22-manifest.json \
  evaluation/results/finfact-round1-predictions.json --max-calls 15
```

The runner supplies only the claim and text evidence to the model. Image-only and no-evidence cases abstain
without a call. It refuses to overwrite predictions or their metadata sidecar.

## Score a recorded run

Predictions are a JSON array of `{ "case_id": "...", "label": "true|false|NEI|abstain" }` objects. Score
them offline with:

```sh
uv run python scripts/evaluate_finfact.py /path/to/finfact.json /path/to/predictions.json \
  --manifest evaluation/finfact/text-69-manifest.json \
  --json --model MODEL_ID --model-revision MODEL_REVISION
```

The command requires exactly one prediction per reference case. For text-evidence cases it reports native
label accuracy, per-label precision/recall/F1, Macro-F1, answer coverage, and accuracy among answered cases.
For unsupported evidence modes it reports safe-abstention rates.
The JSON form applies the IDs-only manifest in exact order and uses the shared attributable result envelope.

These are transparent local diagnostics, not an official Fin-Fact benchmark score. Report the pinned dataset
checksum, model/provider, prompt/configuration, runtime, call count, and both abstention rates with any result.
The checked-in `finfact_*` fixture is invented test data and is not a benchmark sample or baseline.
