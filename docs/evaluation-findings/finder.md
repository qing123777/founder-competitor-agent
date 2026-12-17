# FinDER first-pass findings

Status: **harness smoke-test only**. No official 570-case system run has been recorded yet. The three checked-in
cases are synthetic fixtures that validate the adapter and report shape; they are not evidence of product
quality and must not be used to tune prompts or retrieval against FinDER labels.

## What the fixture demonstrates

| Signal | Fixture result | Interpretation |
|---|---:|---|
| Exact-context Recall@1 | 66.7% | One relevant paragraph was present but ranked second. |
| Exact-context Recall@2 | 100.0% | The smoke pipeline preserves ranked contexts and can expose ranking errors. |
| Recorded RAGAS Context Precision | 83.3% | The deliberately injected distractor lowers precision. |
| Recorded RAGAS Answer Correctness | 83.3% | A paraphrased answer is partly correct rather than an exact string match. |
| Recorded RAGAS Faithfulness | 91.7% | The judge fixture can distinguish grounding from correctness. |
| Normalized exact answer match | 66.7% | Exact match is too brittle to substitute for the native correctness metric. |

These values are fixture construction outcomes, not a baseline measurement.

## Prioritized failure categories and safe responses

1. **Missing real benchmark observations (P0).** Run the frozen 570-case manifest exactly once after the
   independently acquired 10-K corpus, chunker, system configuration, and RAGAS judge are pinned. Preserve
   per-case outputs and timings. Until then, do not claim a FinDER score or select an optimization.
2. **Relevant evidence ranked below distractors (P1).** The fixture proves this failure is observable. A safe
   candidate is a general-purpose reranking stage over a fixed top-10 retrieval set, with context
   deduplication before generation. Develop it on non-FinDER internal queries; accept or reject it using a
   separately frozen development set, not the FinDER evaluation labels.
3. **Brief/ambiguous finance queries (P1).** Candidate mitigations are deterministic acronym/entity
   normalization and conservative query expansion that retains the original query. Log both forms. Build
   the mapping from public domain terminology or non-FinDER development data, never from FinDER answers or
   reference passages.
4. **Numerical reasoning and unit errors (P1).** Route arithmetic stated in retrieved evidence through a
   deterministic calculator, preserve units and periods, and cite the operands. Test generic arithmetic
   invariants independently; do not infer templates from FinDER gold answers.
5. **Correct but differently worded answers (P2).** Keep exact match and token F1 as regression diagnostics
   only. Use the paper's recorded RAGAS Answer Correctness and Faithfulness for the native evaluation and
   pin the judge configuration. Do not optimize responses merely to resemble reference wording.
6. **Unsupported compression (P2).** Require every material answer claim, including computed operands, to be
   traceable to a supplied context. If evidence is insufficient, prefer an explicit limitation over a
   plausible completion.

## First optimization gate

Before changing production behavior, capture retrieval depth, reranker depth, latency, answer, ranked
contexts, and native judge scores per case. Compare candidate changes on non-FinDER development material,
then run FinDER blind. Because the public dataset has only a train split, repeated inspection and tuning on
its case-level failures would contaminate the benchmark; disclose any such inspection and do not present a
post-tuning result as held-out performance.
