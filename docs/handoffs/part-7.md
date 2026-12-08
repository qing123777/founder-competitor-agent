# Handoff: Founder Competitor Agent, part 7

> Superseded by `docs/handoffs/team-2026-12-07.md`; owner's session notes, kept for history.

Written 2026-11-21, updated the same day. Supersedes `docs/handoffs/part-6.md`. Branch: `main-kyve9g` (`main` does not have this work yet). Stage 1 (docs) is nearly done.

## Read first

1. `CLAUDE.md`, `RULES.md`, `GLOSSARY.md`
2. `docs/design-notes.md`: most decisions from this part are here, each dated 2026-11-21
3. `docs/features.md`, `docs/problem-statement.md`, `docs/testing-plan.md`
4. `docs/progress-board.html`: workflow diagram, published at https://claude.ai/artifact/HaY7GgA8JuHNHgUZxnteMB. Edited locally (debate "later", "unknown + reason"), not republished.

Do not re-ask anything marked decided in those files.

## Decided in this part (2026-11-21)

- No paste box. Every unknown shows only its reason.
- Debate (Module 3) is not in the first version.
- Evaluator agent: one component (the old "checker" merged in), a separate Hermes subagent with its own LLM and context. Support check on every claim (code + NLI model), cross-check under fixed rules.
- Loop limit in code: after the evaluator agent sends a claim back once, the main agent gets one more search, then it stops. Run limits: 10 minutes, 100 tool calls (untested).
- Label rules for third-party-only, two official pages, unsupported quote, monthly vs annual (`docs/features.md`). How labels are set: compare code rules, rules + a System 1 decision model, and an LLM on the golden set.
- Knowledge base: fixed, Postgres without vectors, basic facts only (no prices), seeded from existing datasets after the evaluator agent checks each row. Its facts can be claims.
- Competitors: main agent proposes up to 5, founder confirms (counts as a direction question). Search cap 3 rounds per claim (untested).
- Stack: Hermes Agent. Async delegation tested in a sandbox with a fake model: it works; facts in `docs/design-notes.md` (Delegation), including the stateless-HTTP fallback to raise when building the web app.
- Runtime services: Scrapfly and Neon chosen 2026-11-22 (Aiven as manual backup from a seed file); LLM, search and scraping use automatic fallback chains, the database does not. Details in `docs/design-notes.md` (Runtime services).
- New glossary terms: Main agent, Evaluator agent, Knowledge base, Run, Module 1/2/3, Human in the loop. New measures in `docs/problem-statement.md`.
- UI: build a simple UI with Module 1 from the first ticket (tracer bullet needs it); final UI later.
- `CLAUDE.md`: Claude may run the `/` skills itself after telling the user and getting approval.
- Grill skills installed in `~/.claude/skills` (`grill-with-docs`, `grilling`, `domain-modeling`, `grill-me`).
- Official rules read with Playwright (WebFetch gets 403). Judging is 2026-12-19 to 2027-01-08; the demo and its free quotas must last that long (`docs/submission-checklist.md`).
- Second `doc-check` ran; all its fixes applied except the two questions below.

## Open

- Resolved later the same day: M6 (every service free is our own stricter rule), M8 (follow-up from collected evidence stays in the run; new search starts a new run), NVIDIA terms (the user judged a hackathon demo fits).
- Blocking not measured: the user should try about 20 pricing pages from a laptop.
- Prototype `prototypes/founder-flow-prototype.html`: waiting for the user's reaction (still shows the old paste box).
- The organizer's 2026-11-04 update (`CLAUDE.md`) is only partly verified: `curl` shows its preview ("November 16, 2026 — Official Kick-off!"), not the full text.

## Next, in order

1. Done 2026-11-22: docs committed (`0ba533f`, `18390da`).
2. Done 2026-11-22: claim table and golden set drafted and decided (`docs/design-notes.md`, Claim table and Golden set).
3. Done 2026-11-22: `/setup-matt-pocock-skills` (`84747bf`, GitHub Issues) and `/to-spec`: spec is issue #1 (Module 1 plus a simple evidence matrix UI; seams: Run and Providers, agreed with the user).
4. Done 2026-11-22: tickets #2-#16 are sub-issues of #1 with native blocked-by edges. Next: `/implement` #2 (tracer bullet). Original step: `/to-tickets` with a tracer bullet first plus one end-to-end test; each ticket with `tdd`; the first code commit includes `.github/workflows/ci.yml` and the single check command. Ask the user about plan items marked Open when you reach them. If the plan conflicts with the spec, stop and ask.

## User-side

- Create the Devpost entry and invite teammates; merge `main-kyve9g` into `main` when ready.
- Run only one Claude Code window on this session at a time.
- Later: a second claude.ai account with `CLAUDE_CONFIG_DIR`.

## How to talk to the user

Reply in Chinese, names and paths in English. Follow `.claude/output-styles/eli5.md` strictly: short. Grilling rounds: numbered questions, each with a recommended answer, worded so "yes" accepts it. When drawing pages, check with Playwright that no text overlaps shapes, and look at a screenshot before publishing.
