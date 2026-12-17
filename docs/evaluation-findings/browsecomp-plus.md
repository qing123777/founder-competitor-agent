# BrowseComp-Plus diagnostic findings

## Scope

This note evaluates the new offline adapter and its invented three-case fixture. It is not a measurement of
the deployed pricing agent, the official 830-case benchmark, or the 100,195-document corpus. The adapter has
no clock, token, search-call, queue, or model telemetry yet, so no product latency or throughput claim can be
made from these files.

## Fixture signal

The synthetic fixture deliberately mixes successful and failed behavior to exercise the diagnostics:

| Signal | Fixture result | Interpretation |
| --- | ---: | --- |
| Normalized exact answer match | 66.7% | Two of three invented answers match after documented normalization. |
| Evidence Recall@1 / @3 | 16.7% / 83.3% | More depth recovers evidence, but the first result is often weak. |
| Gold Recall@1 / @3 | 33.3% / 100.0% | All invented answer-bearing documents appear by rank three. |
| Evidence / gold nDCG@10 | 62.5% / 71.0% | Relevant documents are present but not consistently ranked first. |
| Citation precision / recall / F1 | 50.0% / 38.9% / 43.3% | The fixture includes an irrelevant citation and an uncited answer. |
| Citation case coverage | 66.7% | One invented case has no correct explicit citation. |

These values only prove the scorer distinguishes expected failure modes. They are not a baseline.

## Prioritized safe optimization targets

1. **Instrument before optimizing.** Record per case: total wall time, model time, each search/read duration,
   search/read counts, documents returned/read, prompt/output tokens, retries, and terminal status. Preserve
   first-seen retrieval order. This is low risk and is required to separate retriever, model, and transport
   bottlenecks.
2. **Bound concurrency across independent cases.** The current adapter loops over cases synchronously. An
   evaluation runner may process independent cases concurrently with a small configurable limit, stable
   output ordering, per-case isolation, and retry budgets. This improves evaluation throughput, not one
   user's single-case latency, and must respect provider and Render limits.
3. **Parallelize only independent document reads.** After a search result set is chosen, independent fixed-
   corpus reads can be gathered concurrently with a tight bound. Do not parallelize agent decisions whose
   later query depends on earlier evidence; that changes behavior and can waste calls.
4. **Cache immutable corpus work.** Cache document reads by `(corpus_revision, docid)` and deterministic
   retrieval by `(corpus_revision, retriever_revision, normalized_query, k)`. Never cache final model answers
   without including model, prompt, decoding, and corpus revisions. Enforce size/expiry bounds.
5. **Use measured, quality-gated expansion.** Start at the product's normal retrieval depth, expand only when
   confidence/evidence coverage is insufficient, deduplicate document IDs, and cap total searches, reads,
   tokens, and time. Compare Recall@K and answer/citation metrics before lowering depth or adding early exit.
6. **Keep citation validation fail-closed.** Retain the adapter's checks that citations exist in the pinned
   corpus and were actually retrieved. Add production telemetry for rejected citations; do not silently drop
   them. Citation precision and recall must be reviewed together to prevent optimizing by citing nothing or
   citing everything.
7. **Separate evaluator concurrency from product concurrency.** Batch parallelism can increase throughput
   while worsening tail latency or exhausting quotas. Report p50/p95/p99 case latency, cases/minute, error
   rate, and rate-limit time at each concurrency level before changing a deployment default.

## Guardrails for the first real run

- Use the deterministic 20-case manifest first; do not implicitly download or load the full corpus in CI.
- Run the exact same manifest, corpus revision, retriever revision, and model settings for comparisons.
- Warm and cold cache runs must be labeled separately.
- Treat normalized exact match as a local diagnostic. The official result requires the upstream judge and
  full protocol.
- Do not expose answers, evidence IDs, gold IDs, or per-query mini-corpora to the system under test.
- Reject any run with missing/extra case IDs, unknown document IDs, or citations not present in retrievals.

The safest first experiment is therefore instrumentation plus a low bounded case concurrency sweep (for
example 1, 2, and 4) on the same 20 cases. Choose a higher default only if answer/retrieval/citation metrics
remain stable, errors do not rise, and both p95 latency and throughput improve within service limits.
