# Handoff: Founder Competitor Agent, part 4

> Superseded on 2026-11-16 by `docs/handoffs/part-5.md`. The "do not bypass" rule below was replaced by `docs/adr/0004-scraping-api-for-bot-blocked-pages.md`.

Written 2026-11-15 at the end of part 3. Part 3's handoff (`docs/handoffs/part-3.md`) is superseded.

## Your first job

Read `CLAUDE.md`. Then check with the user whether `main` now holds the part 3 work (see "Git state"). Then fix the doc-check items below, asking the team decisions as one batch.

## Where things stand

Stage 1 (grilling) is nearly done. Every decision from part 3 is already in the docs. Do not re-ask them:

- `docs/problem-statement.md`: 4 problems with checked sources, 3 objectives, measures, known limits.
- `GLOSSARY.md`: includes Typical customer, Comparable bill, Debate, Citation, Market price range (now the lowest to highest comparable bill).
- `docs/features.md`: comparable bill, debate rules, review card question, card only for conflicting claims, unknown shown with its reason.
- `docs/research-summary.md`: "Time saved estimates" (paper-based method, user's choice; a timed run is the fallback).
- `docs/adr/`: 0001 and 0003 are proposed, 0002 is accepted.

The decision is launch pricing only. Deferred by the user: the details of agentic search and RAG.

## Git state

All work is on branch `claude/eloquent-thompson-wohfup`, pushed. The user chose to merge it into `main`, but the permission check blocked the push to `main` from the cloud session. Either the user allows it, or merges it on GitHub. Until then `main` lacks part 3.

## Open items from the second doc-check run (2026-11-15)

Team decisions:

- **H1 Human checkpoint coverage.** A run with no conflicting claims where the founder presses "I've reviewed this" has no card and no debate. Official wording: the user "reviews, challenges or validates the agent's output before any decision or external action". Likely fix: reviewing the evidence matrix and comparable bills counts as the checkpoint.
- **M1 Outdated cells.** When a newer source replaces an older one, does the cell show the outdated label, or the newer value with a note? It decides what the golden set scores.
- **M4 Prototype.** `prototypes/founder-flow-prototype.html` predates part 3: it gives outdated claims a card, its cards only say "I've seen it", and it has no comparable bill. Update it or mark it out of date. The user wants real clicks with a screenshot after each.
- **M6 Tuned values.** The direction-question limit (3) and search rounds (2-3) have no measure.
- **L6 Access state.** Source or claim, and which state a login wall gets.

No decision needed, just fix: M2 (research summary still says to spot-check; the user chose no spot-check step), M3 (the bill rule should use the founder's pick on a review card), M5 (mark "Honest source fallback" chosen), L1 (debate measure omits "labels misused"), L2 (Grounding's "Target: none" is the deliberate exception), L3 (saved-pages rule is decided), L4 (use "planted trap"), L5 ("range bills" → "a low and a high bill"), L8 (research summary still says "price ranges by pricing unit").

Then run `doc-check` again.

## Environment gotchas

- This repo's cloud environment is a personal one named `founder-competitor-agent`. It allows the Devpost hackathon host and a few source sites (arXiv, Growth Unhinged, Orb, Schematic, The Decoder, Nieman Lab, Indie Hackers). Adding `web.archive.org` and `hn.algolia.com` was rejected by the environments service twice.
- Read the Devpost rules with `curl`; it works here. The `doc-check` fork uses WebFetch and reports the rules as unreadable, so check rule claims yourself.
- Indie Hackers and Nieman Lab sit behind Cloudflare. Do not bypass it. Ask the user to open the page on their phone and send a screenshot; that worked in part 3.
- Research subagents could only read arXiv in full; other sources were search snippets. Mark those unverified.

## Then

Define the claim table and a small golden set: the four failures, comparable bill cases (mixed units, conflicting, unknown), and planted traps in decisions for the debate against a single AI critic. Then the user types `/setup-matt-pocock-skills`, then `/to-spec`.

From 2026-11-16 09:00 Paris the user creates the Devpost entry and invites teammates, and product code may start.

## How to talk to the user

Follow `.claude/personal/preferences.md` and the ELI5 output style in `.claude/output-styles/eli5.md`. Reply in Chinese, keep names and paths in English. The user is fine with batched questions in grilling format, each with a recommendation, answered as "all agree" plus exceptions.

## Suggested skills

- `doc-check`: after the fixes above, and before leaving stage 1.
- `anthropic-skills:grill-with-docs` with `anthropic-skills:domain-modeling`: for the team decisions above and the golden-set design.
- `prototype`: if the user wants the prototype updated.
- `writing-for-agents`: before editing `CLAUDE.md` or a skill.
- The user must type `/setup-matt-pocock-skills`, `/to-spec`, `/to-tickets`, `/implement`.
