# Commands
- Setup (once): `uv run --no-project --python 3.14 python scripts/fetch_hermes.py`, then `uv sync`, then `npm ci` in `web/`, then `uv run playwright install chromium --only-shell`, then `git config core.hooksPath .githooks` (fast pre-commit checks).
- Check (lint, typecheck, frontend build, all tests, image build; CI runs the same; about 15 min): `uv run python scripts/check.py`. Tests need Postgres binaries: set `PG_BIN` to the folder holding `pg_ctl` and `initdb`.
- One test file: `uv run pytest tests/test_run.py`.
- Real keys: each person copies `.env.example` to `.env` (git-ignored, and Claude is denied reading it) and runs with `uv run --env-file .env <command>`.
- Run locally: `uv run uvicorn --factory pricing_agent.main:build` with `DATABASE_URL` and at least one LLM set (tried in this order: `LLM_BASE_URL` + `LLM_API_KEY` + `LLM_MODEL`, then `GROQ_API_KEY`, then `OPENROUTER_API_KEY`). Optional: `FETCH_FIXTURE_DIR` for saved pages, `NLI_URL` for the NLI model. All variables are in `docs/ai-disclosure.md`; frontend dev server: `npm run dev` in `web/`.

# Conventions
- The official rules are the source of truth. Re-check them before relying on them, as the organizer may change them:
  - https://ai-agents-founders-hetic-26.devpost.com/
  - https://ai-agents-founders-hetic-26.devpost.com/rules
- Work in this order: problem statement, metrics and test cases, then the system.
- Mark numbers and competitor claims as unverified until they have a source or our own measurement.
- Testing and CI: read docs/testing-plan.md before cutting tickets, writing tests, or setting up CI.
- Code: read `docs/code-map.md` before opening `src/` or `vendor/hermes-agent`: the run's path through the modules, the test fakes, and the Hermes calls we depend on.

# Gotchas
- The agent may only use open-weight models or free tiers at runtime. Undeclared paid AI means disqualification.
- Declare AI build tools, libraries, templates and open-source components.
- Never commit API keys or credentials. Keep them out of the demo video and workflow exports too.
- The agent needs at least one human checkpoint, and the demo video must show it.
- Shell: use the Bash tool for heredocs (`python - <<'EOF'`), multi-line files and `gh ... --jq`; PowerShell mangles their quoting.
- Projects must be created during the submission period, 2026-11-16 09:00 to 2026-12-18 17:00 Paris. Use 17:00 even though the Devpost banner shows a later time. The organizer's 2026-11-04 update says development starts on 2026-11-16, so write product code only from then, and declare the docs and prototype made before it. Create the Devpost entry and invite teammates once the period opens.

# Workflow
Current state: Modules 1 and 2 are done. Open: #15 (golden set) and #49. Start from `README.md` and `docs/code-map.md`.

Branches: work on `main` through pull requests. `.github/CODEOWNERS` requires the owner's approval before a merge. Old `ticket-*`, `prototype-*` and `main-kyve9g` branches are history: ignore them. Every push to `main` redeploys the hosted demo (`docs/deploy.md`).

`grill-with-docs`, `domain-modeling` and `grilling` are the owner's user-level skills, not in this repo. Teammates can skip them or install their own. Use the skills in this order:
1. `grill-with-docs`: settle open decisions one question at a time, recording them in `GLOSSARY.md` and `docs/adr/`.
2. `prototype`: only when a logic or UI question stays open after grilling. Run `doc-check` before leaving this stage.
3. `/setup-matt-pocock-skills`: once, before the first spec. It edits this file.
4. `/to-spec`, then `/to-tickets`.
5. `/implement`: one ticket at a time. It drives `tdd`, ends with `code-review`, and asks before committing.

Claude may start the skills written with a leading `/` itself: first tell the user which one it is about to run, and run it once they approve (decided 2026-11-21). Use `diagnosing-bugs` for hard bugs and `pr` for PR bodies.

## Agent skills

### Issue tracker

Specs and tickets are GitHub issues in `qing123777/founder-competitor-agent`, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

# Other rules
- Rules that are not commands, conventions, gotchas or workflow live in @RULES.md. Add new ones there.
- The repo owner's personal working preferences are in @.claude/personal/preferences.md. Owner only: teammates ignore it.
- The output style `ELI5` in `.claude/settings.json` is the owner's choice. Teammates may change it locally.
