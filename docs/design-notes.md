# Design Notes

Ideas to revisit after the metrics are set. Sections marked decided are settled; the rest are candidates.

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

Let the agent search again when results are incomplete, up to 2-3 rounds per claim. Then label the claim unknown. The 2-3 is untested: compare 1-4 rounds on the golden set.

## Knowledge base

A teammate's idea, added 2026-11-17. A shared store of basics on AI agent companies, used by the main agent and the evaluator, so search goes after deeper, specific facts. Not decided: vector or relational database, and what goes in it. If vector, use hybrid search (keyword plus vector similarity). Its facts still need a source and a date, like any claim.

## Evaluator in parallel

The evaluator checks claims while search keeps going, instead of after it ends. Untested. It could be an NLI model (natural language inference: does this quote support this claim?), an open-weight model from Hugging Face. Not decided.

## Stack (for now)

Added 2026-11-17, not decided. Build the agents with Hermes Agent (Nous Research, MIT licence). Run them on NVIDIA open-source models, still to explore. Both must be declared in the AI Disclosure, and the models must stay open-weight or free tier.

## Conversation

Support only five kinds of messages:

- Asking about the founder's product and customers before the run, with no search.
- Asking about direction during the search, only when the answer changes what gets searched. The agent decides how many to ask, from 0 up to 3 per run (decided 2026-11-16, backed by "Direction question limit" in `docs/research-summary.md`). Record the count per run. Untested in our domain.
- Asking the founder for a usage number a comparable bill needs. These do not count toward the 3 direction questions.
- Follow-up questions on results, using collected evidence first.
- Off-topic messages, with a short reply that returns to the task.

## Saved pages (decided)

Applies to every page the agent or the team saves, at runtime and in the golden set. Save only pricing pages and About pages. Pricing pages include third-party pages that state a competitor's price, such as a review site, and old snapshots of a pricing page (decided 2026-11-16). Remove people's names and email addresses before saving, because the rules forbid third-party personal data without a legal basis.

## Later, if time allows

- A line in the comparable bill for what a human doing the same work would cost, since buyers compare AI agents with hiring. Not in the first version.

## Golden set


- Include all four failures from `docs/problem-statement.md`, plus normal correct cases.
- Include comparable bill cases with hand-worked answers: mixed pricing units, a conflicting price, and an unknown price.
- Include decisions with planted flaws for the debate test, and one case where most claims are company-claimed or unknown.
- Use saved copies of pages, because live prices change.
- Keep it small. AI can draft questions and find material. A team member must confirm the answers.
- Planted traps in saved pages give answers we control.
