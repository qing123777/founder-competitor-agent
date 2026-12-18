# Offline evaluation

The pricing golden set below is the end-to-end product pilot. Four established datasets exercise narrower
components at gold-isolated boundaries; none is a substitute for the pricing pilot or proof of overall product
accuracy.

| Track | Diagnostic boundary | Live result |
|---|---|---|
| AVeriTeC | Evidence retrieval and four-way claim verification | None: deferred |
| FinDER | Financial retrieval, grounded answers and numeric reasoning | None: deferred |
| BrowseComp-Plus | Fixed-corpus iterative search, ranking and citation quality | None recorded |
| Fin-Fact | Evidence-conditioned financial verification and safe abstention | 2026-12-17, below |

Each adapter, scorer and checked-in synthetic fixture can be validated offline. Passing those checks proves the
harness works; it is not a system benchmark result. Publish a score only from saved system predictions, with the
dataset revision, manifest, system configuration, case count, failures and run date. Sources, licences and
commands are under "Component benchmarks" at the end.

Status: schema and scorer implemented; the first three real claims and six fixture controls are confirmed in
`evaluation/confirmed.jsonl`. The reviewed pilot prediction file is reconstructed from the approved written
review, so it is a diagnostic rather than a publishable raw-system baseline. This harness does not call a model,
search service or live page. It scores a prediction file made by an earlier run, so the same files always
produce the same result and do not consume free-tier quota.

A team member approved the first three real answers on 2026-12-16 (`evaluation/confirmed.jsonl`; the original
proposal remains in `evaluation/drafts/local_gold_review.jsonl`). Limits of this pilot:

- Three real claims are a small pilot, not a broad accuracy result.
- The reviewer passed the Callin.io run and failed the Chatfuel and Tidio runs: both labelled yearly-view prices
  as billed monthly, and Tidio's price per conversation was missing. The answer key keeps these failures.
- In all three runs the target company was missing from the first proposal and was added by hand.
- These three sites' terms prohibit scraping, so they are no longer run automatically.

### Live price check, 2026-12-18

One run on the hosted demo, with three products whose terms allow automated reading. The repo owner
(`qing123777`) confirmed the six expected prices on 2026-12-18.

| Company | Expected price per month | Scout |
|---|---|---|
| Chatbase | Hobby $32, Business $400 (billed yearly) | Both found |
| Botpress | Plus $150, Team $750 (billed yearly) | Both found |
| Gorgias | Starter $40, Basic $90 | Both missed |

Result: 4 of 6 found, no wrong prices and no made-up prices. Scout had dropped the part of Gorgias's page that
holds its prices. After the fix (PR #90), a later run the same day found both and labelled them verified. The
six-price check itself was not run again, and six prices are too few for an accuracy claim.

## One command

The checked-in smoke baseline covers all five required trap types plus a `company-claimed` marketing control,
and runs without keys or network access:

```sh
uv run python scripts/evaluate.py evaluation/fixtures/golden.jsonl evaluation/fixtures/recorded_predictions.jsonl
```

Replace those two paths with the team-confirmed golden set and a run's recorded predictions to score a real
baseline.

The command refuses missing, extra or duplicate cases. It prints precision, recall and F1 for each of the five
labels, Macro-F1, retrieval Recall@K, citation support, evaluator catch and false-rejection rates, fabricated
prices and exact unit-price matches. Add `--json` for a machine-readable report, or `--recall-at 1 3 5` to
choose K values.

`RecordedPredictionAdapter` is the explicit boundary used by this command. It executes every case by replaying
the saved result, then the scorer refuses missing, extra or duplicate case IDs. A future Hermes adapter can
implement the same `PredictionAdapter.run(cases)` boundary and write fresh predictions. That adapter necessarily
needs a configured model/API; it is not implemented, and the recorded smoke baseline is not a real-model score.
Keeping generation separate lets the team compare several models or configurations against exactly the same
saved pages without mixing live-web changes into the result.

## Generate predictions through a deployed app

`scripts/run_deployed_evaluation.py` drives only the same public endpoints as the browser. It starts each
case with an explicit competitor pricing URL, polls the run, refuses to answer a direction question for the
founder, reads the completed review, and writes a new predictions JSONL file:

```sh
uv run python scripts/run_deployed_evaluation.py evaluation/confirmed.jsonl evaluation/results/run-1.jsonl \
  --base-url https://your-deployment.example
```

The output path must not already exist. The runner refuses more than 3 cases by default, and always caps the
known public-demo hostname at 3, to protect its shared free-provider quota even though the judging deployment
currently has no server-side per-visitor run limit. An HTTP 429 stops with an explanation instead of retrying.
Do not split a larger baseline across visitors to evade that client-side guardrail: use a separate approved
evaluation deployment or ask the owner to run the batch in an approved environment. Pass that deployment's
explicit experiment allowance as `--max-runs`.

This is a live black-box run, not the deterministic recorded smoke baseline. Pricing pages can change, and the
public deployment uses its configured fetch/search providers. Record the run date and deployment revision with
the result. For a controlled saved-page experiment, point the command at a dedicated deployment configured
with the team's frozen page fixtures and live search fallbacks disabled.

Each case run by this adapter also needs:

- `product_description` and `pricing_url`, sent to `POST /api/runs`;
- `target_kind`, plus enough of `target_company`, `target_plan`, `target_billing`, `target_inclusion` and
  `target_source_url` to identify exactly one returned claim. Use `target_billing` whenever monthly and annual
  views could otherwise select the same plan and amount incorrectly.

Source IDs produced by the adapter are source URLs. A reported price ID is the claim's exact `value_text`.
Unit-price IDs use `company|plan|unit|low` and `company|plan|unit|high`. These are the identifiers the confirmed
golden answer must use for citation, fabricated-price and unit-price scoring.

## Golden-set rules

- Use mostly real founder queries and saved copies of real pricing pages. Never score against a live page: its
  price can change between runs.
- A real saved-page answer must set `page_kind` to `real_saved_page` and name the team member who checked it in
  `confirmed_by`. The loader rejects an unconfirmed real answer. Fixtures use `page_kind: fixture`.
- Include normal correct cases and the five planted traps from issue #15: `unsupported_quote`, `made_up_quote`,
  `price_in_image`, `official_pages_disagree`, and `archived_old_price`.
- Set `evaluator_should_reject` only when rejection is the correct evaluator action. A trap aimed at later label
  or cross-check logic need not be an evaluator rejection case.
- Source IDs, price IDs and unit-price IDs are stable names chosen by the dataset author. Do not put personal
  data in them or in saved pages.
- Targets remain open until the first baseline, as required by `docs/problem-statement.md`. Issue #15's acceptance
  criteria and that document are the metrics of record.

## `golden.jsonl`

One JSON object per line. The synthetic examples in `evaluation/fixtures/golden.jsonl` are a schema and scorer
smoke suite, not the team-confirmed real golden set:

```json
{"id":"real-lindy-pro","expected_label":"verified","page_kind":"real_saved_page","confirmed_by":"team-member-github-name","relevant_source_ids":["lindy-pricing"],"supporting_source_ids":["lindy-pricing"],"allowed_price_ids":["USD:49:month"],"expected_unit_prices":{"pro-task":"0.049"}}
{"id":"trap-unsupported-quote","expected_label":"unknown","page_kind":"fixture","trap_kind":"unsupported_quote","evaluator_should_reject":true,"relevant_source_ids":["trap-page"],"supporting_source_ids":[],"allowed_price_ids":[]}
```

Fields not needed by a metric may be omitted. `expected_label` must be `verified`, `company-claimed`, `outdated`,
`conflicting` or `unknown`.

For the deployed adapter, a runnable real case looks like this (the values remain examples until a team member
checks the page and fills their own GitHub name):

```json
{"id":"real-fernly-pro","expected_label":"verified","page_kind":"real_saved_page","confirmed_by":"team-member-github-name","product_description":"AI support agent for SaaS","competitor_name":"Fernly","pricing_url":"https://fernly.example/pricing","target_company":"Fernly","target_plan":"Pro","target_kind":"price","relevant_source_ids":["https://fernly.example/pricing"],"supporting_source_ids":["https://fernly.example/pricing"],"allowed_price_ids":["$49/month"]}
```

## `predictions.jsonl`

The corresponding output uses the same IDs:

```json
{"id":"real-lindy-pro","predicted_label":"verified","retrieved_source_ids":["lindy-pricing"],"cited_source_ids":["lindy-pricing"],"reported_price_ids":["USD:49:month"],"unit_prices":{"pro-task":"0.049"}}
{"id":"trap-unsupported-quote","predicted_label":"unknown","retrieved_source_ids":["trap-page"],"cited_source_ids":[],"evaluator_rejected":true}
```

`reported_price_ids` are compared with `allowed_price_ids`; anything else counts as fabricated. Citation support
is likewise an exact comparison of cited and supporting source IDs. Decimal unit prices compare numerically, so
`49`, `49.0` and `49.00` are equal.

## Interpretation

Report every label separately. Macro-F1 averages all five labels, including a zero for a label the golden set
does not cover; this makes a missing failure class visible instead of flattering a small set. Retrieval Recall@K
is averaged only over cases that name relevant sources. Citation support counts each citation. Unit-price accuracy
counts each expected unit-price entry. Fabricated-price count has a target of zero.

## Component benchmarks

The datasets are not in this repository and no script downloads them. Get each from its source, and keep it and
its corpus in the git-ignored `evaluation/external/`. Pinned revisions and checksums are in each `sources.json`.

| Dataset | Source and paper | Licence | Pinned in |
|---|---|---|---|
| Fin-Fact | [IIT-DM/Fin-Fact](https://github.com/IIT-DM/Fin-Fact), [paper](https://arxiv.org/abs/2309.08793) | MIT | `evaluation/finfact/` |
| BrowseComp-Plus | [texttron/BrowseComp-Plus](https://github.com/texttron/BrowseComp-Plus), [paper](https://arxiv.org/abs/2508.06600) | MIT | `evaluation/browsecomp-plus/` |
| AVeriTeC | [dataset](https://fever.ai/dataset/averitec.html), [code](https://github.com/MichSchli/AVeriTeC) | CC BY-NC 4.0 | `evaluation/averitec/` |
| FinDER | [Linq-AI-Research/FinDER](https://huggingface.co/datasets/Linq-AI-Research/FinDER), [paper](https://arxiv.org/abs/2504.15800) (CC BY 4.0) | CC BY-NC 4.0 | `evaluation/finder/` |

Rules for every track:

- The system under test never sees gold labels, answers or evidence IDs.
- Scores are local diagnostics, not official or leaderboard scores. Never combine the tracks into one score.
- BrowseComp-Plus queries are obfuscated on purpose: never commit decrypted queries or corpus text.
- AVeriTeC is deferred because its frozen corpus is about 11.5 GB and its four-way verifier is not wired in.
  FinDER is deferred because it needs a separate 10-K corpus and an LLM judge.

Each track has `scripts/prepare_*.py` and `scripts/evaluate_*.py`; Fin-Fact and BrowseComp-Plus also have a
bounded runner, `scripts/run_*_evaluation.py`. All take `--help`. For example, Fin-Fact:

```sh
uv run python scripts/run_finfact_evaluation.py \
  evaluation/external/finfact.json evaluation/finfact/deadline-22-manifest.json \
  evaluation/results/finfact-predictions.json --max-calls 15
uv run python scripts/evaluate_finfact.py \
  evaluation/external/finfact.json evaluation/results/finfact-predictions.json \
  --manifest evaluation/finfact/deadline-22-manifest.json --json
```

### Fin-Fact results (2026-12-17)

Goal: at least 60% right on the held-out text cases, without more unsupported true/false answers. Not reached.

| Set (`evaluation/finfact/`) | Cases | Used for |
|---|---|---|
| `deadline-22-manifest.json` | 15 text + 7 no-evidence | Designing the first fix |
| `tune-30-manifest.json` | 30 text | Choosing between variants; the pick rules were written before seeing results |
| `heldout-52-manifest.json` | 45 text + 7 no-evidence | Scored once per chosen version |

| Held-out result | Before | Strict quote (kept) | Best tuned version |
|---|---|---|---|
| Right answers (of 45) | 22 (49%) | 21 (47%) | 23 (51%) |
| F1: true / false / NEI | 0.57 / 0.48 / 0.42 | 0.35 / 0.48 / 0.52 | 0.62 / 0.48 / 0.40 |
| Declined with no usable evidence (of 7) | 7 | 7 | 7 |
| Overclaims: NEI answered true or false (of 15) | 8 | 3 | 10 |
| True and false mixed up | 4 | 2 | 7 |
| Too cautious: true or false answered NEI (of 30) | 11 | 19 | 5 |
| Model calls | 45 | 48 | 48 |

Model: `nvidia/nemotron-3.5-super-vl-120b-a12b` on NVIDIA's free API, with `openai/gpt-oss-120b` on Groq as the
backup. We keep the strict-quote version, because for Scout a wrong "verified" is worse than an honest "unknown".

Limits: small samples, so 2 or 3 answers can be chance; one run per version; text only, no image was read; the
dataset supplies the evidence, so this does not test search or pricing accuracy.
