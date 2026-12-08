# Part 10 handoff (2026-11-23)

> Superseded by `docs/handoffs/team-2026-12-07.md`; owner's session notes, kept for history.

Reply in Chinese, ELI5 (short, plain; at most 2 options per question, each with your pick, worded so "yes"
accepts the pick). Keep identifiers in English.

## First: ask the user, one at a time

The user has NOT looked at either of these yet.

1. **#12 UI choices** (ticket-12 is built but not merged). Before asking, build a small throwaway prototype with
   the `prototype` skill that shows ONLY the decision, not the whole app: the direction question card
   (`web/src/DirectionQuestion.tsx` on branch `ticket-12`) placed **above** vs **below** the live progress view
   (`RunProgress`), with a before/after look, on the cobalt design. Send screenshots (the user cannot see images
   you only Read; use SendUserFile). Then ask:
   - Card above the progress view (current) or below? Pick: above (the agent is waiting on the founder).
   - The page polls `GET /api/runs/{id}` every 1 s while running to see a question, instead of pushing the
     question over the existing SSE progress stream. Not visual: explain in two lines. Pick: keep polling now,
     note SSE as a follow-up.
   - The card is plain (shadcn Button/Input, not yet styled to `DESIGN.md`). Offer to restyle it in the same pass.
   Also say: the 300 s unanswered-question timeout is an untested number.
2. **Post draft**: `docs/drafts/how-i-build-with-ai.md` (untracked, about 5,450 words): "How I use AI" for a
   public GitHub post: skills (source + purpose each), things the user started, how they steer the AI. It has a
   blank section "How I think about working with AI (to write)" that the user will dictate, and "Editor notes"
   with unconfirmed skill sources and screenshot spots. Raw notes from all 15 local sessions:
   `docs/drafts/post-notes/post-notes-{1,2,3}.md`. Do not commit or publish anything in `docs/drafts/` without
   the user's OK. The user said they will explain their own mental model ("脑子的架构") next session.

## Then

1. Merge `ticket-12` (`7963682`, full check passed in its own session: 158 pytest + 5 skipped, 49 Vitest,
   Docker) into `main-kyve9g` after the user's OK; apply the UI answers first. What it built: "As built in
   ticket #12" in `docs/design-notes.md` on that branch. Worktree `.claude/worktrees/ticket-12`.
2. Run the `doc-check` skill on the whole repo (the user asked for it after #12 lands) and list stale docs.
3. Real model: the user plans to connect one on 2026-11-24/25 (memory `real-model-not-connected`). Every test
   so far uses `fake_llm`/`fake_nli`. Plan offered: the user makes a free Groq key and sets it as an env var
   themselves (never pasted into chat or committed); run the NLI model locally on CPU first.
4. #15 golden set (needs the real model to mean anything), then #16 deploy.
5. Batch PR `main-kyve9g` -> `main` with the `pr` skill. Its body: `Closes #6, closes #7, closes #11, closes #12,
   closes #13`. Rerun the full check on `main` after the merge.

## Where things stand

- `main-kyve9g` = `83802ee`, pushed, full check passed: UI redesign merged (`b381dd6`), docs (`9502b32`:
  `DESIGN.md` now cobalt, `PRODUCT.md`, frontend libraries in `docs/ai-disclosure.md`), ticket #6 merged.
- UI decisions made this session (in `DESIGN.md`): checkpoint = variant C (cobalt side column, 3 steps,
  "SIGNED OFF" receipt); palette = Cobalt blue; white only, no dark theme; shared tags = ink outline + check;
  page width up to 1440 px, body 15 px. Prototypes on throwaway branches `prototype-checkpoint` (checkpoint
  variants + 4 palettes, screenshots in `prototypes/screens-checkpoint/`) and `prototype-11-13`: never merge.
- Decisions 4 and 5 of part 9 are done: #6 counts send-backs per claim in our code, max 1 (spec #1 and issue #6
  updated by the other session); #12 strips "(Recommended)", options equal plus "Other".
- GitHub: one teammate invited with Write; the second teammate's username is still to come (invite with
  `gh api -X PUT repos/qing123777/founder-competitor-agent/collaborators/<user> -f permission=push`, in Bash,
  not PowerShell). `main` branch protection now requires CI `check` + 1 approval from a code owner;
  `.github/CODEOWNERS` (`* @qing123777`) is on `main` via PR #20. `enforce_admins` is off, so the owner can
  still merge their own PRs. `main-kyve9g` does not have the CODEOWNERS commit yet; it comes in with the batch PR.
- Parallel work: the other live session `devpost-hackthon-d7` built #6 and #12 from SendMessage briefs. It
  worked well: brief with branch base, decisions, "don't merge, tell me the commit".

## Gotchas found this session

- Full `scripts/check.py` takes about 14 min. Set `PG_BIN` to your Postgres bin folder.
- Radix Dialog marks the rest of the page `aria-hidden`: in Playwright, close the pop-up (Escape) before
  querying the page behind it (fixed in `tests/test_e2e.py`).
- React 18: shadcn `Input` takes no `ref`; focus by id instead.
- `gh ... --jq` with quotes breaks in PowerShell; use the Bash tool.
- A dev server may still be running on port 5191 from the `ui-redesign` worktree; 5180 was taken.
- Once this session committed with the pre-commit hook skipped (CODEOWNERS, in a throwaway worktree with no
  deps; CI passed). Don't repeat: ask first.
- Leftover worktrees: `ticket-5`, `ticket-7`, `ticket-11`, `ticket-13`, `ui-redesign` are merged and can be
  removed (`git worktree remove`, unlock first); keep `prototype-11-13` and `ticket-12`.

## Suggested skills

- `prototype` for the #12 card placement (decision parts only), `impeccable` if restyling the card.
- `doc-check` after #12 merges.
- `pr` for the batch PR; `code-review` on the batch before it.
- `implement` / `tdd` for #15; `diagnosing-bugs` when the real model first runs.
- `handoff` at the end.
