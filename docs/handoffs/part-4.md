# Handoff: Founder Competitor Agent, part 4

Written 2026-11-15. Part 3 is superseded. Decisions settled in part 3 are in `GLOSSARY.md`, `docs/features.md`, `docs/problem-statement.md`, `docs/research-summary.md` and `docs/adr/`. Do not re-ask them.

## First

- The branch `claude/eloquent-thompson-wohfup` holds all part 3 work. The user said to merge it into `main`, but pushing to `main` from the cloud session was blocked by the permission check. Confirm with the user that `main` now has it.
- Submission period opens 2026-11-16 09:00 Paris. The user creates the Devpost entry and invites teammates. Product code starts only from then.

## Still open

Deferred by the user: the details of agentic search and RAG.

From the second `doc-check` run on 2026-11-15. Team decisions:

- **H1 Human checkpoint coverage.** The glossary says review cards and the debate are checkpoints. A run with no conflicting claims where the founder presses "I've reviewed this" has neither. The official rule: the user "reviews, challenges or validates the agent's output before any decision or external action". Likely fix: reviewing the evidence matrix and comparable bills is itself the checkpoint.
- **M1 Outdated cells.** When a newer source replaces an older one, does the cell show the outdated label, or the newer value with a note? It decides what the golden set scores.
- **M4 Prototype is out of date.** It gives outdated claims a card, its cards say only "I've seen it", and it has no comparable bill. Update it or mark it out of date.
- **M6 Tuned values.** The direction-question limit (3) and search rounds (2-3) have no measure.
- **L6 Access state.** Does it belong to the source or the claim, and which state does a login wall get?

Fixes that need no decision: M2 (research-summary still says to spot-check), M3 (bill rule ignores the founder's pick), M5 (mark "Honest source fallback" chosen), L1, L2, L3, L4 ("planted flaw" vs "planted trap"), L5 ("range bills"), L8.

## Then

Define the claim table and a small golden set, including comparable bill cases and planted traps for the debate test. Then the user types `/setup-matt-pocock-skills`, then `/to-spec`.
