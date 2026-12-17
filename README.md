# Founder Competitor Agent

An agent that shows founders of AI agent products what their competitors charge, with every fact sourced and labelled.

- Scope: AI agent products only. A product that is clearly not one gets a plain "outside what I cover" note and no competitor search.
- It never suggests a price. The founder decides.

## Live demo

- App: <https://pricing-app-4moo.onrender.com>
- The judging demo currently has no per-visitor run limit; shared free-provider quotas can still be exhausted.
- It runs on Render's free tier, which sleeps when idle. The first load takes about a minute.
- <https://pricing-nli.onrender.com> is the NLI helper service the app calls. It has no page for people.

How it is hosted and deployed: `docs/deploy.md`.

## Start here

1. `docs/handoffs/team-2026-12-07.md`: what is done, what is open, and where everything is.
2. `CLAUDE.md`: commands, conventions and workflow.

## Setup on a new machine

You need:

- [uv](https://docs.astral.sh/uv/). It installs Python 3.14 for you.
- Node.js 24 with npm.
- Postgres. Its binaries are needed for tests. A running database is needed to run the app.
- Docker, only for the image-build step of `scripts/check.py`. Without it, that step is skipped.

Steps, from the repo root:

```sh
uv run --no-project --python 3.14 python scripts/fetch_hermes.py
uv sync
(cd web && npm ci)
uv run playwright install chromium --only-shell
git config core.hooksPath .githooks
```

Then copy `.env.example` to `.env` and fill in your own free keys. `.env` is git-ignored. Never commit it.

## Run locally

1. Create a Postgres database, for example `createdb pricing`.
2. Set `DATABASE_URL` in `.env` to it, for example `postgresql://postgres@localhost:5432/pricing`. The app creates its tables at startup.
3. Set at least one LLM: `LLM_BASE_URL` + `LLM_API_KEY` + `LLM_MODEL`, or `GROQ_API_KEY`, or `OPENROUTER_API_KEY`.
4. Start the NLI model in a second terminal:

   ```sh
   uv run --no-project --with-requirements nli-requirements.txt python -P src/pricing_agent/nli_server.py
   ```

   Then set `NLI_URL=http://127.0.0.1:8765`. Without `NLI_URL`, no claim can be verified.
5. Start the app: `uv run --env-file .env uvicorn --factory pricing_agent.main:build`.
6. For the frontend dev server, run `npm run dev` in `web/`.

Every environment variable is listed in `docs/ai-disclosure.md`.

## Tests

- Tests start their own throwaway Postgres. Set `PG_BIN` to your Postgres bin folder (the one holding `pg_ctl` and `initdb`). It is not needed when `pg_ctl` is on your `PATH`.
- All checks, as CI runs them (about 15 min): `uv run python scripts/check.py`.
- One test file: `uv run pytest tests/test_run.py`.
- Offline evaluation smoke baseline: `uv run python scripts/evaluate.py evaluation/fixtures/golden.jsonl evaluation/fixtures/recorded_predictions.jsonl`. It checks the schema and scorer; it is not a real-model score. See `docs/evaluation.md`.
- Deployed evaluation runner: `scripts/run_deployed_evaluation.py` drives the normal web API and writes predictions without bypassing visitor limits. The 25 unconfirmed real-case drafts and teammate review workflow are under `evaluation/drafts/`.
- External component harnesses cover AVeriTeC, FinDER, BrowseComp-Plus and Fin-Fact. Their checked-in fixtures
  test the harnesses only; use the pinned manifests and save real system predictions before reporting a score.
  See `docs/evaluation.md` and the benchmark-specific guides.
- Testing approach: `docs/testing-plan.md`.

## Claude Code settings

`.claude/settings.json` sets the output style `ELI5`. That is the owner's choice. Change it locally if you prefer another style. `.claude/personal/` holds the owner's personal preferences. Teammates can ignore it.

## Licence and credits

Models, services, libraries and build tools, with their licences: `docs/ai-disclosure.md`.
