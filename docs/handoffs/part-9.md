# Part 9 handoff (2026-11-23)

> Superseded by `docs/handoffs/team-2026-12-07.md`; owner's session notes, kept for history.

Next session: **first ask the user the open decisions below, one at a time**, then build. Reply in Chinese, ELI5 (short, plain; at most 2 options per question, each with your pick, worded so "yes" accepts the pick). Keep identifiers in English.

## Where things stand
- `main` has tickets #2-#5, #8-#10, #14 (PRs #17, #18, #19). Batch review fixes and ADR 0005 are in #18.
- `main-kyve9g` (HEAD `0be201c`, pushed) = `main` + #11, #13, #7, merged and fully checked (each merge: full `scripts/check.py` incl. Docker; last: 132 pytest + 5 skipped, 43 Vitest). **No PR open yet.** Open issues: #6, #7, #11, #12, #13, #15, #16 (+ spec #1). #7, #11 and #13 close when the next PR merges: put `Closes #7, closes #11, closes #13` in its body.
- What each ticket built and left open: the "As built in ticket #N" sections and "Left open after the batch review" in `docs/design-notes.md`. Decisions: `docs/adr/` (0005 = Hermes inside the app, progress from Postgres over SSE). Terms: `GLOSSARY.md`.
- **UI redesign direction** is on branch `ui-redesign` (`1233742`, worktree `.claude/worktrees/agent-abbc071a72c45b162`, NOT merged). Tailwind 4 + shadcn/ui, white, black/dark grey, no blue; `PRODUCT.md`, `DESIGN.md`; preview route `#/design-preview/<describe|competitors|run|evidence|review>`; screenshots in that worktree under `docs/design/preview/`. It was built on `96ecdc3`, before #11/#13/#7 landed. It restyled existing screens and mocked #11/#13; the real `CompetitorProposal.tsx` and `RunProgress.tsx` (plain, on `main-kyve9g`) still need the new look.
- Throwaway prototype for #11/#13 variants: branch `prototype-11-13` (never merge). The user picked: **#13 = variant A** (two cute agent characters, a line between them, claims travel along it, caption below, click opens details with a pop-up); **#11 = variant B's concentric overlap map + variant A's tag table**.

## Open decisions: ask the user first, in this order
1. **Checkpoint style**: a black panel while open (the only black block), turning into a white "receipt" after review? Pick: yes.
2. **White only**: drop the dark theme? (The user asked for white.) Pick: yes.
3. **Shared tags** in #11: black outline with a check (solid black looked heavy)? Pick: yes.
4. **#6 send-back counting**: the spec says count `spawn`/`steer`/`continue` of `delegate_task`, but since #4 our code spawns evaluator agents and models never see `delegate_task`, so steer/continue cannot happen. Pick: count send-backs per claim in our code (max 1), drop the steer/continue acceptance line and update spec #1 and ticket #6.
5. **#12 "(Recommended)"**: Hermes `clarify` adds "(Recommended)" to the first option. Pick: strip it; all options equal plus "Other". (ADR 0005: direction questions go through our own API, not Hermes' `/clarify` endpoint.)
6. **Product name**: the user will decide with a teammate; the wordmark stays "[Name]" (`web/src/components/Shell.tsx` and `web/index.html` on `ui-redesign`). Don't push it; just remind them.
7. **#16 deploy** (when reached): where the NLI model and the app run. No claim can be verified until `NLI_URL` points at a running NLI model. Free with no card only (`RULES.md`).
8. **NVIDIA**: left out of the LLM chain (free terms unclear). Ask only if the user raises it.

## Then build (subagents in worktrees are fine; see memory)
1. After decisions 1-3: bring `ui-redesign` up to `main-kyve9g` and restyle the real #11 (`CompetitorProposal.tsx`: overlap map + tag table) and #13 (`RunProgress.tsx`: two-agent view per prototype A) components, plus the checkpoint. Use the `impeccable` skill (installed at `~/.claude/skills/impeccable`). Declare Tailwind, shadcn/ui, lucide, Public Sans, JetBrains Mono in `docs/ai-disclosure.md`. Show the user screenshots before merging.
2. #6 cross-check and send-back (#13 already has `progress.sent_back()` waiting; #8's `RunBudget.use_round` waits for re-search).
3. #12 direction questions (needs #11, done). Counting rule from #11: confirming competitors counts as 1 of 3, counted when the proposal is shown.
4. #15 golden set (needs #5, done), then #16 deploy.
5. One PR per batch from `main-kyve9g`, `pr` skill, then rerun the full check on `main` after the merge.

## Gotchas found this session
- Disk was freed (about 98 GB free now). RAM is still tight: Claude Code kills background shells on low memory. Keep at most 3 subagents running and close Chrome or Oracle if needed.
- `core.autocrlf=true` on this laptop: `.gitattributes` forces LF, but new worktrees can still show CRLF in `web/` and fail biome. Convert to LF in the working copy. Many files in the main checkout show as modified because of line endings only (`git diff --ignore-cr-at-eol` is empty). The user may run `git checkout -- .`; don't stage them.
- Pre-commit lint scanned `.claude/worktrees/`. It is ignored in `.gitignore` now.
- Worktree agents need `vendor/hermes-agent` copied from the main checkout plus `uv sync` and `npm ci`.
- Prototype/dev servers: the user's iPhone iOS is too old for claude.ai artifacts ("This browser isn't supported"). For phone viewing, use `npm run dev -- --host 0.0.0.0` on Wi-Fi (laptop IP was `192.168.68.103`), or send screenshots.
- On the usage-limit notice: write the next handoff. The session resumes after reset if left open; resume paused subagents with SendMessage (only this session can).
- Leftover worktrees under `.claude/worktrees/` (ticket-5/7/11/13 merged; `prototype-11-13` and `ui-redesign` still needed). Remove merged ones with `git worktree remove`, unlocking first, and delete only merged local branches (`git branch -d`).

## Suggested skills
- `implement` per ticket (drives `tdd`, ends with `code-review`); `code-review` on the batch before the PR; `pr` for the PR body.
- `impeccable` for the UI work; `prototype` if a new UI question opens.
- `domain-modeling` when a term or ADR changes (e.g. decision 4 updates the spec and the glossary).
- `diagnosing-bugs` for hard failures; `handoff` at the end.
