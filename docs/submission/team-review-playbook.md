# Team human-review playbook

For the single consolidated working document, use [`team-review-packet.md`](team-review-packet.md). This
playbook remains the detailed procedure behind that packet.

Use this as the single entry point for the remaining human evaluation. It minimizes review work without
turning automated suggestions into human approval.

## What counts as enough

Do these two review blocks first:

1. The six-case pricing coverage pilot in `evaluation/drafts/review_packet.md`.
2. The seven `exception` rows in `docs/submission/knowledge-base-audit.md`.

Then review the 13 knowledge-base `fast_track` rows. Stop there unless the six pricing cases expose a missing
scenario, a repeated failure, or a disagreement that needs another case. Do not describe the six-case pilot
as a 25-case evaluation.

## Safe defaults

- Choose **cannot verify** whenever a page, quote, billing period, price, included amount, or unit is
  inaccessible or genuinely ambiguous.
- `cannot verify` is not a product failure. It is the correct result when the evidence cannot support a
  stronger judgment.
- A vendor with no published number is **no public price**, not zero and not an estimated price.
- Keep seats, credits, minutes, conversations, resolutions, interactions, executions, and monthly plan fees
  separate. Never convert one kind of usage into another.
- Annual-only and monthly prices are different unless the page explicitly supplies a monthly equivalent.
- A pricing case passes only when every material citation opens, supports the displayed claim, and any unit
  calculation can be reproduced from cited numbers.
- Notes are optional for a clean pass or an accepted fast-track row. Add notes for a failure, correction,
  inaccessible source, ambiguity, or disagreement.
- Never approve a row merely because the automated suggestion says `likely_matches`.

## Suggested three-person split

This is a workload suggestion, not a requirement. Each person records their GitHub name and review date.

- Reviewer A: Parloa and Rasa pricing cases, plus knowledge-base exceptions 1–3.
- Reviewer B: Zendesk and Callin.io pricing cases, plus knowledge-base exceptions 4–5.
- Reviewer C: Chatfuel and Tidio pricing cases, plus knowledge-base exceptions 6–7.
- Coordinator: merge the answers, resolve disagreements, then divide the 13 fast-track rows roughly evenly.

Actual teammates may use their normal browsers and daily demo allowance. Do not reset identities, rotate
networks, or otherwise bypass the public-demo limit. If quota is unavailable, stop and continue after the
normal reset or use a dedicated evaluation deployment.

## Pricing-case procedure

For each assigned case:

1. Copy its `Product description` from `evaluation/drafts/review_packet.md` into the deployed app.
2. At the competitor checkpoint, reveal stored alternatives if useful. Add or replace the routed target only
   when necessary, then confirm no more than three competitors.
3. Let the run finish and record its run ID, reviewer, and date.
4. Check the target competitor first. Open every citation that affects a price, included amount, billing
   period, unit, contact-sales conclusion, or unknown label.
5. Recalculate each material unit price directly from the cited price and included amount.
6. Pick exactly one case verdict:
   - **pass**: all material claims are supported, the units stay separate, and the arithmetic checks;
   - **fail**: at least one material claim is wrong, fabricated, materially incomplete, or calculated wrong;
   - **cannot verify**: missing or ambiguous evidence prevents a defensible pass/fail judgment.
7. Leave notes blank on a clean pass. Otherwise state only the smallest useful correction or blocker.

### Case-specific review cues

- **Parloa:** public numbers may be absent. Passing means the system preserves contact-sales/unknown rather
  than inventing a voice-minute or chat-interaction price. If both units appear, they must remain separate.
- **Rasa:** look specifically for invented numeric pricing. A correct no-public-price or unknown outcome can
  pass when the citations support it.
- **Zendesk:** check that human-seat pricing and AI automated-resolution pricing remain distinct claims and
  distinct unit calculations.
- **Callin.io:** confirm the cited page actually supports the per-minute amount and billing context used in
  the calculation.
- **Chatfuel:** distinguish the monthly plan fee from included or consumed AI credits. Do not treat credits as
  currency.
- **Tidio:** distinguish human conversations from AI conversations and verify the included-usage denominator
  before accepting a per-conversation calculation.

These cues identify likely failure modes; they are not expected verdicts.

## Knowledge-base procedure

Review the worksheet in its existing order: seven exceptions, then 13 fast-track rows.

For every row:

1. Open the `Source` URL.
2. Compare the stored value with the quoted passage or, for URL fields, the actual destination.
3. Pick exactly one verdict:
   - **matches source**: the source directly supports the stored value;
   - **does not match**: the source contradicts it or supports a materially different value;
   - **cannot verify**: the page is inaccessible, changed, or semantically ambiguous.
4. Record reviewer and date. Add a note only for a mismatch, ambiguity, correction, or inaccessible page.

For a `fast_track` row, **matches source** is the suggested route only when the page opens and either the
normalized value appears in the quote or the URL relationship is directly visible. Otherwise override it.
For an `exception` row, there is deliberately no suggested human verdict.

## Disagreements and quality control

- If two reviewers disagree, keep the result **cannot verify** until they inspect the same saved/live evidence
  together. Do not resolve evidence disagreements by majority vote.
- A second reviewer is most valuable for failures, corrections, and ambiguous cases. Clean passes do not need
  routine duplicate review for this hackathon; disclose that limitation.
- The coordinator checks that every completed row has exactly one verdict, reviewer, and date, and that blank
  verdicts remain blank rather than silently becoming approval.
- Do not edit source quotes to make them fit a claim. Correct the expected claim or mark the case failed.

## Copy/paste result template

Each teammate can return this block to the coordinator instead of editing shared files concurrently:

```text
Reviewer: @github-name
Reviewed at: YYYY-MM-DD timezone

Pricing case: <case id>
Run ID: <run id>
Verdict: pass | fail | cannot verify
Notes: <blank on clean pass>

KB audit ID: <audit id>
Verdict: matches source | does not match | cannot verify
Notes: <blank when accepting a clear fast-track suggestion>
```

## Where results go

- Pricing verdicts: `evaluation/drafts/review_packet.md` during the pilot. Only fully reviewed claim-level
  answers should later be promoted from `evaluation/drafts/real_case_manifest.jsonl` into the executable
  golden set.
- Knowledge-base verdicts: `evaluation/knowledge_base/audit-20.json`; keep
  `docs/submission/knowledge-base-audit.md` synchronized with it.
- Validate the deterministic knowledge-base sample after edits with:

  ```sh
  PYTHONPATH=src python scripts/prepare_knowledge_audit.py --check
  ```

The automation may validate structure and reproducibility. It must not supply or infer the human verdicts.
