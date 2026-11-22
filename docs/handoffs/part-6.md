# Handoff: Founder Competitor Agent, part 6

> Superseded by `docs/handoffs/part-7.md`.

Written 2026-11-21. Supersedes `docs/handoffs/part-5.md`. Branch: `main-kyve9g` (`main` does not have this work yet). Stage 1 (docs) is not finished.

## Read first

1. `CLAUDE.md`, `RULES.md`, `GLOSSARY.md`
2. `docs/handoffs/part-5.md` (decisions settled there; do not re-ask them)
3. `docs/progress-board.html`: the current backend workflow diagram, published as a private artifact at https://claude.ai/artifact/HaY7GgA8JuHNHgUZxnteMB. To change it, publish the same file with the Artifact tool and pass that `url`.
4. `docs/design-notes.md`: candidates, marked decided or not

## Done since part 5

- Time saved: the manual side stays the cited estimate from published studies (2-3.5 hours, `docs/research-summary.md`). The rules accept a "reasonably estimated" saving. The agent side must be our own measurement.
- Workflow drawn (the user's description): founder → main agent (0-3 follow-ups) → Module 1 agentic RAG (search tool + evaluator agent checking claims in parallel) → Module 2 evidence matrix → founder checkpoint → Module 3 debate (optional). A shared knowledge base feeds the main agent and the evaluator.
- Added to `docs/design-notes.md` as candidates, not decided: knowledge base (vector or relational; hybrid search if vector), evaluator in parallel (maybe an NLI model from Hugging Face), stack for now (Hermes Agent + NVIDIA open-source models, still to explore).

## Open

- Prototype `prototypes/founder-flow-prototype.html`: still waiting for the user's reaction.
- Knowledge base: database type and what goes in it. Its facts need a source and date like any claim.
- Module 3 debate: in the first version or later.
- Models: pick NVIDIA open-weight models and check they are free at runtime.
- ScrapingBee (ADR 0004, proposed); search rounds 2-3 untested; blocking not measured (the user must try ~20 pricing pages from a laptop; this cloud env cannot reach those sites).

## Next, in order

1. Run `doc-check`; the new design-notes sections have not been checked against the other docs.
2. Grill the open items above with `grill-with-docs`, one question at a time.
3. Define the claim table and a small golden set.
4. Ask the user to type `/setup-matt-pocock-skills`, then `/to-spec`.

User-side: create the Devpost entry and invite teammates; merge `main-kyve9g` into `main` when ready.

## How to talk to the user

Reply in Chinese, names and paths in English. Follow `.claude/output-styles/eli5.md` strictly: short. Per question: one line why, one line pick. When drawing pages, check with Playwright that no text overlaps shapes, and look at a screenshot before publishing.
