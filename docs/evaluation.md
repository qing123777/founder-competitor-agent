# Offline evaluation

The pricing golden set below is the end-to-end product pilot. Four established datasets exercise narrower
components at gold-isolated boundaries; none is a substitute for the pricing pilot or proof of overall product
accuracy.

| Track | Diagnostic boundary | Guide |
|---|---|---|
| AVeriTeC | Evidence retrieval and four-way claim verification | `docs/averitec.md` |
| FinDER | Financial retrieval, grounded answers and numeric reasoning | `docs/finder.md` |
| BrowseComp-Plus | Fixed-corpus iterative search, ranking and citation quality | `docs/browsecomp-plus.md` |
| Fin-Fact | Evidence-conditioned financial verification and safe abstention | `docs/finfact.md` |

Each adapter, scorer and checked-in synthetic fixture can be validated offline. Passing those checks proves the
harness works; it is not a system benchmark result. Publish a score only from saved system predictions, with the
dataset revision, manifest, system configuration, case count, failures and run date. See
`docs/evaluation-optimization-plan.md` for the frozen execution and optimization protocol.

Status: schema and scorer implemented; the first three real claims and six fixture controls are confirmed in
`evaluation/confirmed.jsonl`. The reviewed pilot prediction file is reconstructed from the approved written
review, so it is a diagnostic rather than a publishable raw-system baseline. This harness does not call a model,
search service or live page. It scores a prediction file made by an earlier run, so the same files always
produce the same result and do not consume free-tier quota.

The approved first real cases and their conservative defaults are recorded in
[`docs/submission/golden-set-review.md`](submission/golden-set-review.md). The original proposal remains in
`evaluation/drafts/local_gold_review.jsonl`; the promoted answer key is `evaluation/confirmed.jsonl`.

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
  --base-url https://pricing-app-4moo.onrender.com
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

