# Deploying the hosted demo

How the public demo runs (ticket #16), and how to run your own copy. Everything is on free tiers with no card
(`RULES.md`); the limits below are in `docs/ai-disclosure.md`, with their sources.

Live demo: https://pricing-app-4moo.onrender.com (deployed 2026-12-06). The first visit after 15 minutes idle
shows Render's "waking up" page for about a minute.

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

Both services deploy from the branch `main-kyve9g` with Auto-Deploy on: a push there rebuilds both. A redeploy
takes the app down for about a minute.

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
| `RUNS_PER_VISITOR_PER_DAY` | `3` on the demo. Unset: no limit |
| `VISITOR_HASH_SECRET` | Any long random string (secret; Render's "Generate" button) |

All variables, with the optional ones, are listed in `docs/ai-disclosure.md`. Keys live only in the host's
environment, never in git.

### Limits on the demo

- Per visitor (session cookie): `RUNS_PER_VISITOR_PER_DAY` runs a day. Per IP address: 3 times that, so a visitor
  who clears cookies is still capped. 10 follow-up questions per run. Code: `src/pricing_agent/visitor_limit.py`.
  Over the limit, the app answers 429 and the page shows its reason.
- Render free: 0.1 CPU and 512 MB per service, sleeps after 15 minutes idle, 750 instance hours a month shared
  by both services. A run on it takes longer than locally: the competitor proposal alone took about 3 minutes
  on 2026-12-06.

## After judging (2027-01-08)

The demo must stay up from 2026-12-19 to 2027-01-08. After that, revoke every key it uses:

- [ ] NVIDIA API catalog: delete the demo's key.
- [ ] Groq: delete the demo's key.
- [ ] OpenRouter: delete the demo's key.
- [ ] Render: suspend `pricing-app` and `pricing-nli` (or delete them).
- [ ] Neon: delete the `pricing-demo` project, or reset its password.
- [ ] Rotate `NLI_API_KEY` and `VISITOR_HASH_SECRET` if the services are kept.

Give the demo its own key at each provider, apart from the keys used in development, so revoking them breaks
nothing else.
