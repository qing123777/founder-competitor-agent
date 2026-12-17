# Deferred benchmark handoff: AVeriTeC and FinDER

This is the backup handoff for the two benchmarks intentionally excluded from the deadline package. Do not let
either delay Fin-Fact, BrowseComp-Plus, the demo or submission.

## AVeriTeC

Purpose: frozen-corpus evidence retrieval and four-way fact verification.

Ready now:

- pinned provenance and checksums in `evaluation/averitec/sources.json`;
- deterministic balanced 100-case manifest in `evaluation/averitec/dev-100-manifest.json`;
- leakage-safe adapter, fixtures, diagnostics and tests; and
- official-score instructions in `docs/averitec.md`.

Still required:

1. Download and verify the 11.5 GB frozen development knowledge store.
2. Implement the real four-way verifier behind `AVeriTeCVerifier`; do not rename the pricing binary support
   check into AVeriTeC labels.
3. Run the fixed 100 cases first, save native predictions and configuration, then use the official evaluator.
4. Run all 500 development cases only if the 100-case diagnostic is stable and time permits.

Expected effort: roughly 8–18 hours for the first valid 100-case result, assuming credentials and adequate disk
and network access.

## FinDER

Purpose: financial retrieval, grounded answers and numerical reasoning over 10-K documents.

Ready now:

- pinned dataset provenance in `evaluation/finder/sources.json`;
- deterministic 570-case subset preparation;
- leakage-safe adapter and deterministic diagnostics; and
- strict RAGAS judge-provenance validation.

Still required:

1. Confirm the CC BY-NC evaluation use and acquire the official dataset export.
2. Independently acquire and freeze the 10-K corpus; never build retrieval documents from gold references.
3. Implement the production retriever/answerer and save predictions.
4. Freeze RAGAS version, judge model/revision, prompt, temperature, retrieval depth and corpus checksum before
   judging. Keep deterministic diagnostics separate from native RAGAS metrics.

FinDER is the larger operational job. Do not begin it unless corpus acquisition, judge credentials and enough
time for 570 cases are already secured.

## Resume checklist

- Start from the current `main` and run the existing benchmark tests.
- Keep third-party datasets and corpora in ignored `evaluation/external/`.
- Save raw outputs before translation or scoring.
- Never publish fixture scores as real benchmark results.
- Report AVeriTeC and FinDER separately from the pricing, Fin-Fact and BrowseComp-Plus tracks.
