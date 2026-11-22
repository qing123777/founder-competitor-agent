# Handoff: Founder Competitor Agent, part 5

> Superseded on 2026-11-21 by `docs/handoffs/part-6.md`.

Written 2026-11-16. Supersedes `docs/handoffs/part-4.md`. Branch: `main-kyve9g` (holds part 3 and 4 work; `main` does not yet).

## Done in part 4

Decided and recorded (do not re-ask): reviewing the evidence matrix counts as a human checkpoint (H1); outdated cells show the newer value, older one noted as outdated (M1); direction questions: agent decides, 0-3 (M6, evidence in `docs/research-summary.md`); access state belongs to the source, login wall = blocked "needs login" (L6); blocked pages get a button that opens a small paste/screenshot box (reversed 2026-11-21: no paste box). A value the founder enters in the paste box is a founder-entered value: not a claim, no label. Part 4's no-decision fixes are done. Hermes Agent is allowed by the rules if runtime models are free or open-weight.

## Open

- ScrapingBee chosen for now (ADR 0004, proposed). Replace it if it fails during implementation or a better free option turns up.
- Search rounds (2-3): test 1-4 rounds on the golden set.
- M4 done: `prototypes/founder-flow-prototype.html` updated on 2026-11-16 (cards only for conflicting claims, card answer changes the comparable bill, outdated as a note, unknown with reason, paste box for a blocked price). All 4 walkthroughs clicked with real mouse clicks. Waiting for the user's reaction.
- Then run `doc-check`, then the claim table and golden set (see part 4 "Then").
- Measure blocking: try about 20 competitor pricing pages from a laptop. This cloud environment cannot reach those sites.

## How to talk to the user

Reply in Chinese, names and paths in English. Follow `.claude/output-styles/eli5.md` strictly: the user finds replies too long. Per question: one line why, one line pick.
