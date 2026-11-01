# Design Notes

Ideas to revisit after the metrics are set. Only the conversation scope is decided.

## Checker

Run an extra checker per claim using fixed rules, not a model judging how complex the query is.

| Claim | Handling |
|---|---|
| From the official pricing page, and the quote matches | Code check only |
| Only the company says it | Label company-claimed |
| Third-party source only, sources conflict, or the page will not open | Run the checker |

Compare this with checking every claim on the golden set. Keep the rules if accuracy stays about the same.

## Search

Let the agent search again when results are incomplete, up to 2-3 rounds per claim. Then label the claim unknown.

## Conversation

Support only three kinds of messages:

- Asking about the founder's product and customers before the run, with no search.
- Follow-up questions on results, using collected evidence first.
- Off-topic messages, with a short reply that returns to the task.

## Golden set

- Include all four failures from `docs/problem-statement.md`, plus normal correct cases.
- Use saved copies of pages, because live prices change.
- AI can draft questions and find material. People must confirm the answers.
- Planted traps in saved pages give answers we control.
