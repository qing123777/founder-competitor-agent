# Deploying the hosted demo

How the public demo runs (ticket #16), and how to run your own copy. Everything is on free tiers with no card
(`RULES.md`); the limits below are in `docs/ai-disclosure.md`, with their sources.

## Status

| Service | URL | For |
|---|---|---|
| `pricing-app` | https://pricing-app-4moo.onrender.com | People: the live demo. First deployed 2026-12-06 |
| `pricing-nli` | https://pricing-nli.onrender.com | The app only: the NLI model. No page for people |

- Both deploy from `main`. Every push to `main` rebuilds and restarts them.
- A restart takes the app down for about a minute and interrupts any live run.
- Avoid pushes to `main` during judging, 2026-12-19 to 2027-01-08.
- Render's free tier sleeps after 15 minutes idle. The first visit after that shows Render's "waking up" page for about a minute.
- The services use the team's own keys. There are no demo-only keys (decided 2026-12-07).
- After judging, rotate or delete those keys and suspend both services (checklist at the end).

## The pieces

| Piece | Where | Built from |
|---|---|---|
| Web app: FastAPI, Hermes, the React build | Render free web service `pricing-app`, Frankfurt | `Dockerfile` |
| NLI model (ONNX DeBERTa-v3-small, 8-bit) | Render free web service `pricing-nli`, Frankfurt | `nli.Dockerfile` (`src/pricing_agent/nli_server.py`) |
| Postgres | Neon free project, AWS Frankfurt | The app creates its tables at startup |
| LLMs | NVIDIA API catalog first, then Groq, then OpenRouter `:free` | Keys in the app's environment |
| Search | Hermes keyless search | No key |

The app and the NLI model are two services because together they do not fit one 512 MB free instance. The app
wakes the NLI service in the background when a run starts (`HttpNLI.wake`), so its cold start overlaps the
competitor proposal.

Both services have Auto-Deploy on for the branch `main`. Until 2026-12-08 they deployed from `main-kyve9g`,
which is now retired.

## Run your own copy

1. **Database.** Create a free Neon project (or any Postgres). Copy its pooled connection string (the host
   ends in `-pooler`).
2. **NLI service.** On Render: New → Web Service → this repo, Language Docker, Dockerfile path `nli.Dockerfile`,
   instance type Free. Set one variable, `NLI_API_KEY`: any long random string. Its URL is `NLI_URL` below.
   A `GET` on it wakes it and says when the model is ready; scoring (`POST`) needs
   `Authorization: Bearer <NLI_API_KEY>`.
3. **App.** New → Web Service → this repo, Language Docker, Dockerfile path `Dockerfile`, instance type Free,
   health check path `/`. Set the variables below, then deploy.
4. Open the app's URL and start a run.

### The app's variables

| Variable | Value |
|---|---|
| `DATABASE_URL` | The Postgres connection string (secret) |
| `LLM_BASE_URL`, `LLM_MODEL` | `https://integrate.api.nvidia.com/v1`, `nvidia/nemotron-3.5-super-vl-120b-a12b` (any free OpenAI-compatible endpoint works) |
| `LLM_API_KEY` | That endpoint's key (secret) |
| `GROQ_API_KEY`, `OPENROUTER_API_KEY` | Fallback LLMs (secret, optional; at least one LLM is required) |
| `NLI_URL`, `NLI_API_KEY` | The NLI service's URL, and the same key as on that service (secret) |
| `SECURE_COOKIES` | `1` (the site is served over HTTPS) |
| `RUNS_PER_VISITOR_PER_DAY` | Leave unset on the demo: no limit (decided 2026-12-15, also for judging) |
| `VISITOR_HASH_SECRET` | Only needed if the run limit is turned on |

All variables, with the optional ones, are listed in `docs/ai-disclosure.md`. Keys live only in the host's
environment, never in git.

### Limits on the demo

- No run limit: `RUNS_PER_VISITOR_PER_DAY` is unset, so anyone can start as many runs and follow-up questions as
  they like. If it is ever set, each visitor gets that many runs a day, one network address 3 times that, and
  10 follow-up questions per run; over the limit the page explains why
  (`src/pricing_agent/visitor_limit.py`).
- Render free: 0.1 CPU and 512 MB per service, sleeps after 15 minutes idle, 750 instance hours a month shared
  by both services. A run on it takes longer than locally: the competitor proposal alone took about 3 minutes
  on 2026-12-06.

## After judging (2027-01-08)

The demo must stay up from 2026-12-19 to 2027-01-08. It uses the team's own keys, the same ones used in
development. There are no demo-only keys (decided 2026-12-07). So after judging, rotate or delete each key, and
update the `.env` of anyone who still uses it:

- [ ] NVIDIA API catalog: rotate or delete the team's key.
- [ ] Groq: rotate or delete the team's key.
- [ ] OpenRouter: rotate or delete the team's key.
- [ ] Render: suspend `pricing-app` and `pricing-nli` (or delete them).
- [ ] Neon: delete the `pricing-demo` project, or reset its password.
- [ ] Rotate `NLI_API_KEY` and `VISITOR_HASH_SECRET` if the services are kept.
