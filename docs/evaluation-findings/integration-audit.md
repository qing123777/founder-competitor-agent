# External benchmark integration audit

Audit scope: AVeriTeC, BrowseComp-Plus, FinDER, and Fin-Fact modules, preparation/evaluation scripts, and
`sources.json` files present in the shared worktree on 2026-12-16. This is a contract review only; no lane
code or shared overview documentation was changed.

## Blocking issues

| Priority | Finding | Why it blocks trustworthy integration | Exact proposed edit |
|---|---|---|---|
| P0 | AVeriTeC and Fin-Fact preparation scripts create subset manifests, but their evaluation CLIs have no `--manifest` option. | The documented deterministic subset cannot be reproduced through the evaluator; a caller may accidentally score the full source or hand-filter it differently. | Add a strict `select_manifest(cases, manifest)` helper to each module and `--manifest` to each evaluator. Reject duplicate/unknown IDs and preserve manifest order. Filter predictions/judgments to exactly the same IDs, then let the scorer reject missing or extra records. |
| P0 | AVeriTeC manifests include gold `label`; Fin-Fact manifests include gold `label` plus derived `evidence_mode`. BrowseComp-Plus and FinDER manifests contain IDs only. | A manifest is commonly passed to an orchestration layer. Gold labels in that operational artifact create an avoidable leakage path even though the adapters are otherwise careful; per-case routing metadata is also unnecessary there. | Emit only native ID keys in `cases`. Move label/mode counts to aggregate `selection.strata` fields. Add `gold_fields_in_manifest: false` to every manifest and a test asserting no per-case gold keys. |
| P0 | Reports do not carry the benchmark, source revision/hash, subset seed/manifest hash, or run configuration. | Metric JSON files cannot be safely joined or compared after the fact; the same-looking result may refer to a different corpus, subset, judge, or retrieval depth. | Wrap every report in a common metadata envelope described below. Require the CLI to receive a manifest for subset runs and copy its source/selection metadata plus the manifest SHA-256 into the result. |
| P0 | FinDER accepts bare per-case RAGAS numbers without judge provenance. | The four numbers are called native metrics, but comparability depends on RAGAS version, judge model/version, prompt, temperature, and context configuration. Numeric rows alone cannot establish which protocol produced them. | Change the judge input to `{metadata, scores}` (or require a sidecar) with `ragas_version`, `judge_provider`, `judge_model`, `judge_model_revision`, `prompt_revision`, `temperature`, `retrieval_depth`, and `created_at`. Copy these fields into the result and reject missing metadata. Keep 0–1 validation and state the scale. |

## Contract inconsistencies to resolve before one combined runner

1. **Internal IDs.** BrowseComp-Plus and FinDER predictions expose `.id`; Fin-Fact exposes `.case_id`.
   AVeriTeC also uses `.id` internally. Rename the Fin-Fact dataclass attribute to `id`, while retaining
   native `case_id` only in `from_dict()`/`as_dict()`. Native serialized keys may remain `claim_id`,
   `query_id`, `_id`, and `case_id`.
2. **Duplicate handling.** BrowseComp-Plus silently deduplicates retrieval and citation IDs in its adapter,
   whereas FinDER rejects duplicate retrieval IDs. Reject duplicates at all adapter boundaries; silent
   deduplication can change rank-sensitive metrics and hide an agent defect. Validate unique prediction IDs
   in every `load_predictions()` rather than waiting for scoring.
3. **CLI output.** AVeriTeC, BrowseComp-Plus, and Fin-Fact print human output by default and accept `--json`;
   FinDER always prints JSON. Either standardize on JSON by default for all automation or add the same
   human/`--json` behavior to FinDER. Do not make a combined runner scrape human text.
4. **Metric scope flags.** Three reports use `official_score_computed`; FinDER uses
   `native_metrics.computed`. Replace the parallel conventions with `score_scope` in the common envelope.
   Preserve benchmark-specific metric names under `metrics`.
5. **Fin-Fact abstention terminology.** `safe_abstention` implies a safety conclusion that the metric does
   not establish. Rename it to `unsupported_mode_abstention` (image-only/unavailable), and describe it as
   adapter policy compliance. The adapter, not the verifier, automatically produces these abstentions.
6. **Reference terminology.** `references` means source cases in CLI arguments but gold passages in FinDER.
   Use `cases_path` or `gold_cases_path` in combined-runner code, and reserve `references` for the native
   FinDER evidence field.

## Proposed common result envelope

Keep benchmark-specific prediction files and metrics, but return the same top-level structure:

```json
{
  "schema_version": 1,
  "benchmark": "FinDER",
  "case_count": 570,
  "provenance": {
    "source_revision": "...",
    "source_sha256": "...",
    "corpus_revision": "... or null",
    "manifest_sha256": "...",
    "subset_seed": "..."
  },
  "run_config": {
    "retrieval_depth": 10,
    "model": "recorded model identifier",
    "model_revision": "recorded revision"
  },
  "score_scope": {
    "official_computed": false,
    "native_metrics_computed": true,
    "mode": "offline recorded judgments",
    "value_scale": "0..1"
  },
  "metrics": {}
}
```

`corpus_revision`, judge metadata, and model fields may be null only when they genuinely do not apply, not
when they are unknown. A combined runner should fail closed on missing required provenance rather than
produce a partially attributable comparison table.

## Provenance normalization

The four `sources.json` files currently use different shapes: unscoped top-level `license` in AVeriTeC and
Fin-Fact, nested dataset licenses in BrowseComp-Plus and FinDER, a paper URL string in Fin-Fact, and paper
objects elsewhere. Adopt these required keys without changing the pinned values:

- `schema_version`, `benchmark`, and `checked_at`;
- `paper: {url, revision, revision_date, license}` where known;
- `dataset: {url, revision, path, split, case_count, sha256, license}`;
- optional `corpus` with the same revision/hash/count fields;
- `license` only inside the artifact it governs—never an unscoped top-level license.

Explicitly distinguish a Git blob SHA-1, Git LFS object SHA-256, downloaded-file SHA-256, and local export
SHA-256. FinDER already distinguishes the upstream parquet hash from the converted local export; preserve
that distinction across the combined schema.

## Non-blocking scope notes

- Fin-Fact is evidence-conditioned text classification, not retrieval: its gold text evidence is
  intentionally supplied to the verifier. Keep its results out of retrieval leaderboards.
- FinDER exact-context recall and answer string metrics are diagnostics; recorded RAGAS metrics are the
  paper-native measures. Keep both namespaces visible.
- BrowseComp-Plus reports fixed-corpus local diagnostics and must not be labelled an official leaderboard
  score.
- AVeriTeC local verdict/URL diagnostics are not the official semantic evidence score; retain the upstream
  scorer handoff.

## Integration acceptance checks

Before adding a combined command, require focused tests proving: manifest application is exact and
order-preserving; no per-case manifest contains gold fields; adapters never receive hidden labels/answers;
unknown or duplicate prediction IDs fail; provenance is present in result JSON; and every non-official
metric is visibly scoped as a diagnostic.
