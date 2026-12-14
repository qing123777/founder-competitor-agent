# Draft real-case review queue

`real_case_manifest.jsonl` is a 25-case, in-domain queue for running the deployed app. It is deliberately not
the executable golden set: every case is `unconfirmed`, all expected outputs are blank, and the pricing URLs
and units are routing hints copied from the knowledge base seed (removed 2026-12-14, ADR 0007), not ground
truth.

The cases cover customer support, voice agents, app and agent builders, email and meeting assistants, AI
employees, and contact centres. Their review focuses span public and undisclosed prices, credits, seats,
minutes, conversations, executions, outcomes, resolutions, mixed units, plan inclusions, citations, and unit
prices. The five synthetic traps required by issue #15 remain in `evaluation/fixtures/golden.jsonl`; do not
pretend that a real vendor page contains a trap it does not contain.

## Run and confirm one case

1. Open the deployed app and paste the case's `product_description` exactly.
2. At the competitor checkpoint, record the proposed names. If the target company is absent, use the UI to
   reveal more candidates or add/replace it using `pricing_url_hint`. Confirm no more than three competitors.
3. Let the run finish. Record its ID from the `/runs/<id>` address in `deployed_run_id`.
4. Open every citation and compare the highlighted passage with the value and label. Do not accept a page URL
   alone as support.
5. For every plan, hand-calculate the unit price from the cited price and included amount. Keep separate units
   separate; contact sales, annual-only prices and unreadable pages stay unknown under the project rules.
6. Record the checked competitor list and claim answers in `confirmed_competitors` and `confirmed_claims`.
   A confirmed claim needs its expected label, source ID/URL, exact supporting quote (or the reason none is
   available), allowed price ID, and expected unit price when applicable.
7. Set `reviewer` to the teammate's GitHub name, `reviewed_at` to the review date, and `review_status` to
   `confirmed`. One teammate is enough for this hackathon, but the submission must disclose that limitation.
8. Promote reviewed claims—not the unreviewed manifest row—to the real golden JSONL accepted by
   `scripts/evaluate.py`, with `page_kind: "real_saved_page"` and `confirmed_by` set. Score only a saved run;
   do not revisit a live page later and silently change the answer.

The hosted demo currently permits three runs per visitor per 24 hours. Plan at least nine days for one browser
to execute all 25 cases, or split the review among teammates without attempting to evade the intended limit.

## Review fields

- `target_company` and its hints route the case; they are never expected answers.
- `confirmed_competitors` becomes the reviewed list of names and pricing URLs shown in the completed run.
- `confirmed_claims` becomes a list of hand-checked claim records. Leave it `null` until review is complete.
- `evaluation_focus` is a coverage checklist, not a claim that the page has that property.
- `deployed_run_id`, `reviewer`, and `reviewed_at` make each answer traceable to one immutable run and one human.

Never add personal data from a page, copy API keys, or mark an answer confirmed because an AI generated it.

## Prepare the queue

Run this before assigning review waves:

```sh
uv run python scripts/prepare_pricing_review.py
```

It validates that every row is unique, unconfirmed and unanswered; checks only URL status and redirects; and
writes `url_audit.json` plus a three-runs-per-day `review_packet.md`. The audit never retains page bodies.
A reachable or redirected URL is only routing metadata: it does not confirm a price, quote, label or unit.
Access-blocked URLs still require review through the deployed app's normal fetch chain.
