# Handoff: Founder Competitor Agent, part 5

Written 2026-11-16. Supersedes `docs/handoffs/part-4.md`. Branch: `main-kyve9g` (holds part 3 and 4 work; `main` does not yet).

## Done in part 4

Decided and recorded (do not re-ask): reviewing the evidence matrix counts as a human checkpoint (H1); outdated cells show the newer value, older one noted as outdated (M1); direction questions: agent decides, 0-3 (M6, evidence in `docs/research-summary.md`); access state belongs to the source, login wall = blocked "needs login" (L6); blocked pages get a button that opens a small paste/screenshot box. Hermes Agent is allowed by the rules if runtime models are free or open-weight.

## Open

- ScrapingBee chosen for now (ADR 0004, proposed). Replace it if it fails during implementation or a better free option turns up.
- New open question: how a value pasted by the founder is labelled.
- Search rounds (2-3): test 1-4 rounds on the golden set.
- M4: update `prototypes/founder-flow-prototype.html` now that decisions are made. Click through with real clicks and a screenshot after each.
- No-decision fixes from part 4's list still to do: M2, M3, L1, L2, L3, L4, L5, L8 (M5 done). See `docs/handoffs/part-4.md`.
- Then run `doc-check`, then the claim table and golden set (see part 4 "Then").
- Measure blocking: try about 20 competitor pricing pages from a laptop. This cloud environment cannot reach those sites.

## How to talk to the user

Reply in Chinese, names and paths in English. Follow `.claude/output-styles/eli5.md` strictly: the user finds replies too long. Per question: one line why, one line pick.
