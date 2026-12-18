# Scout

Scout shows founders of AI-agent products what their competitors charge, with every price checked and linked to
its source. The founder confirms the competitors before anything is priced. Scout never suggests a price.

## Try it free

| What | Where |
|---|---|
| Live app, no sign-up, no key | https://pricing-app-4moo.onrender.com |
| NLI helper service the app calls (no page for people) | https://pricing-nli.onrender.com |

The free server sleeps when idle, so the first visit takes about a minute. A run takes about 5 minutes. There is
no per-visitor run limit, but heavy use can use up the shared free model quota for a while.

To try it: describe an AI-agent product in one sentence (for example "An AI meeting notes tool for small teams"),
click **Find competitors**, check the list, click **Confirm competitors**, then open any price to see its source.

## Run it locally

You need [uv](https://docs.astral.sh/uv/) (installs Python 3.14), Node.js 24 with npm, and Postgres. Docker is
only needed for the image-build step of the full check.

Setup, once, from the repo root:

```sh
uv run --no-project --python 3.14 python scripts/fetch_hermes.py
uv sync
(cd web && npm ci)
uv run playwright install chromium --only-shell
git config core.hooksPath .githooks
```

Then copy `.env.example` to `.env` and add your own free keys. `.env` is git-ignored: never commit it.

| Setting | What to set |
|---|---|
| Database | `DATABASE_URL`, e.g. `postgresql://postgres@localhost:5432/pricing` (create it with `createdb pricing`; tables are made at startup) |
| At least one LLM | `LLM_BASE_URL` + `LLM_API_KEY` + `LLM_MODEL`, or `GROQ_API_KEY`, or `OPENROUTER_API_KEY` |
| NLI model | `NLI_URL=http://127.0.0.1:8765` after starting it (below). Without it, no claim can be verified |
| Everything else | Optional; all listed in `docs/ai-disclosure.md` |

Run:

```sh
# terminal 1: the NLI model
uv run --no-project --with-requirements nli-requirements.txt python -P src/pricing_agent/nli_server.py
# terminal 2: the app
uv run --env-file .env uvicorn --factory pricing_agent.main:build
```

For the frontend dev server, run `npm run dev` in `web/`.

## Tests

| What | Command |
|---|---|
| Everything CI runs (about 15 min) | `uv run python scripts/check.py` |
| One test file | `uv run pytest tests/test_run.py` |
| Offline evaluation check | `uv run python scripts/evaluate.py evaluation/fixtures/golden.jsonl evaluation/fixtures/recorded_predictions.jsonl` |

Tests start their own throwaway Postgres: set `PG_BIN` to the folder holding `pg_ctl` and `initdb` if it is not
on your `PATH`. More: `docs/testing-plan.md`, `docs/evaluation.md`.

## Submission documents

| Document | File |
|---|---|
| Project page | `docs/submission/project-page.md` |
| Architecture | `docs/submission/architecture.md` |
| AI Disclosure | `docs/submission/ai-disclosure.md` |
| Time-Saved Report | `docs/submission/time-saved-report.md` |
| Human Judgment | `docs/submission/human-judgment.md` |
| Responsible AI | `docs/submission/responsible-ai.md` |
| Demo script | `docs/submission/demo-script.md` |

## For the team

Commands, conventions and workflow: `CLAUDE.md`. Hosting and deploys: `docs/deploy.md`. `.claude/settings.json`
sets the owner's output style; change it locally if you like. Licences of every model, service and library:
`docs/ai-disclosure.md`.
