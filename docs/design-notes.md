# Design Notes

Ideas to revisit after the metrics are set. Only the conversation scope is decided.

## Checker

Run an extra checker per claim using fixed rules, not a model judging how complex the query is.

| Claim | Handling |
|---|---|
| From the official pricing page, and the quote matches | Code check only |
| Only the company says it | Label company-claimed |
| Third-party source only, sources conflict, or the page will not open | Run the checker to look for another source. If none settles it, follow the fallback in `docs/features.md` |
| Source date is old or missing | Run the checker to look for a newer source |

Compare this with checking every claim on the golden set. Keep the rules if each label's scores stay about the same. Set the threshold once baselines exist.

## Search

Let the agent search again when results are incomplete, up to 2-3 rounds per claim. Then label the claim unknown.

## Conversation

Support only four kinds of messages:

- Asking about the founder's product and customers before the run, with no search.
- Asking about direction during the search, only when the answer changes what gets searched. At most 3 questions per run. The limit is a starting value, to be tested.
- Follow-up questions on results, using collected evidence first.
- Off-topic messages, with a short reply that returns to the task.

## Later, if time allows

- A line in the comparable bill for what a human doing the same work would cost, since buyers compare AI agents with hiring. Not in the first version.

## Golden set

- Save only pricing pages and About pages. Remove people's names and email addresses before saving, because the rules forbid third-party personal data without a legal basis.

- Include all four failures from `docs/problem-statement.md`, plus normal correct cases.
- Use saved copies of pages, because live prices change.
- Keep it small. AI can draft questions and find material. A team member must confirm the answers.
- Planted traps in saved pages give answers we control.
