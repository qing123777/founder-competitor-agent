# BrowseComp-Plus offline diagnostic

This lane measures search-agent behavior against BrowseComp-Plus's **fixed corpus**. It never uses live web
search. It reports transparent local retrieval, citation, and normalized exact-answer diagnostics; it does
**not** run the benchmark's Qwen3-32B answer judge and must not be described as an official or leaderboard
BrowseComp-Plus score.

## Safety and reproducibility boundary

- The official release contains 830 queries and a 100,195-document corpus. The query release is roughly
  2.78 GB at the pinned revision, before separately loading the corpus. No project script downloads either.
- Source revisions are pinned in `evaluation/browsecomp-plus/sources.json`.
- `prepare_browsecomp_plus.py` accepts only an explicit local decrypted JSON/JSONL path. Obtain and decrypt
  it using the upstream repository's documented process; opt in to any large download yourself.
- The generated subset manifest contains query IDs and provenance, never answers or relevance labels.
- At execution time, `BrowseCompSystemAdapter` gives an agent only the query ID, query text, and a fixed-corpus
  interface. Gold answers and evidence/gold document IDs remain on the evaluator side.
- The checked-in `browsecomp_plus_*_sample.json` files are invented fixtures, not benchmark examples or results.

The upstream repository and both Hugging Face dataset revisions were read on 2026-12-16 and are recorded in
the source metadata file. Re-pin deliberately before treating a newer release as equivalent.

## Prepare a small deterministic manifest

After following the official decryption instructions and obtaining a local file:

```bash
uv run python scripts/prepare_browsecomp_plus.py \
  --source /path/to/browsecomp_plus_decrypted.jsonl \
  --manifest evaluation/browsecomp-plus/diagnostic-manifest.json \
  --count 20
```

Selection hashes the fixed seed and query ID, so it is stable even if input rows are reordered. Recheck it
later with the same arguments plus `--check`. The manifest records the local source file SHA-256 and pinned
query/corpus revisions. It does not extract a per-query mini-corpus: doing so would reveal which documents
are relevant. The system must search the same explicitly provisioned fixed corpus for every case.

## Record and evaluate a run

Predictions are a JSON array (JSONL is also accepted):

```json
{
  "query_id": "...",
  "answer": "...",
  "retrieved_docids": ["ordered", "first-seen", "document-ids"],
  "cited_docids": ["documents", "explicitly", "cited"]
}
```

Every cited document must have been retrieved. The loader and adapter reject duplicate retrieval or citation
IDs instead of silently changing rank-sensitive metrics, and the adapter rejects IDs outside the supplied fixed
corpus.

The reduced live runner uses a local SQLite FTS5 index and enforces both the per-case and total call ceilings:

```sh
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
```

The upstream queries are intentionally obfuscated. Decrypt them only with the upstream procedure, keep all
plaintext in the ignored `evaluation/external/` directory, and never commit cases or corpus text.
Evaluate a recorded run without network or model calls:

```bash
uv run python scripts/evaluate_browsecomp_plus.py \
  /path/to/browsecomp_plus_decrypted.jsonl \
  /path/to/predictions.json \
  --manifest evaluation/browsecomp-plus/diagnostic-manifest.json \
  --json --model MODEL_ID --model-revision MODEL_REVISION
```

Machine-readable output uses the shared attributable result envelope, including the source and manifest
hashes, subset seed, model revision, metric scope, and case count.

Reported metrics are:

- evidence and gold Recall@5/10/100 plus binary nDCG@10;
- macro citation precision, recall, F1, and case coverage against the union of evidence and gold documents;
- deterministic exact answer match after case-folding, punctuation removal, whitespace folding, and English
  article removal.

These answer diagnostics are intentionally stricter and cheaper than the upstream LLM judge. For a result of
record, use the official repository at the pinned revision, its complete corpus, run format, judge, and
submission procedure. Do not compare this subset's numbers with the official leaderboard.
