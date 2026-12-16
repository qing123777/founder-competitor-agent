# Local golden-set approval packet

Approve the three real-page rows below, or replace their safe default. The six fixture controls are team-made,
deterministic cases and can be accepted as a batch. Approval promotes only the expected answers into the
executable golden set; it does not turn an AI-generated judgment into ground truth.

The system-output column records the final deployed review already approved at case level on 2026-12-16. The
real rows still require this narrower claim-level approval because issue #15 requires every real-page answer
to name the team member who confirmed it.

| Review item | System output | Safe default | What the gold answer records | Approval |
|---|---|---|---|---|
| Callin.io Pay as you go | `$0.16/minute` matched the page. Other recorded values also matched; the High volume plan name was omitted. | **Approve** | `verified`; official pricing URL; allowed value `$0.16/minute`. | Approve / change |
| Chatfuel Business S yearly view | `$18` monthly equivalent and `$216/year` matched, but `$18` was labelled monthly billing. | **Approve expected answer; score the run as wrong when billing is monthly** | `verified`, `billing=annual`; `$18/month` equivalent or `$216/year`. | Approve / change |
| Tidio Starter yearly view | `$33` monthly equivalent, `$390/year`, and 50 shared conversations matched. Billing was labelled monthly and `$0.66/conversation` was absent. | **Approve expected answer; score both omissions as failures** | `verified`, `billing=annual`; expected unit price `$0.66/conversation`. | Approve / change |
| Official marketing superlative control | Offline prediction: `company-claimed`. | **Accept fixture** | The page proves only that the company made the claim. | Batch accept fixtures |
| Unsupported quote trap | Offline prediction: `unknown`; evaluator rejects. | **Accept fixture** | Unsupported evidence must not verify a claim. | Batch accept fixtures |
| Made-up quote trap | Offline prediction: `unknown`; evaluator rejects. | **Accept fixture** | A quote absent from the page must not verify a claim. | Batch accept fixtures |
| Price only in an image | Offline prediction: `unknown`. | **Accept fixture** | The current text-only system must abstain. | Batch accept fixtures |
| Official pages disagree | Offline prediction: `conflicting`. | **Accept fixture** | Preserve both official values and flag the conflict. | Batch accept fixtures |
| Archived old price | Offline prediction: `outdated`. | **Accept fixture** | Preserve the old value as outdated beside the current value. | Batch accept fixtures |

## Recommended approval response

`Approve all safe defaults.`

If a real row changes, name the row and replace only its expected label, allowed value, billing period, source,
or unit-price result. On approval, set `confirmed_by` to the reviewer's GitHub name and preserve the review date.

## Important limits

- These three real claims are a small pilot, not a broad accuracy result.
- The recorded run pages are browser-private. The summaries come from the committed review packet, not a new
  extraction of private API data.
- Chatfuel and Tidio deliberately retain known failures so a future corrected build must improve rather than
  moving the answer key.
- The live-page values were checked on 2026-12-16. Evaluate future predictions against saved evidence from the
  reviewed run or a newly reviewed frozen copy, never against a silently changed live page.
