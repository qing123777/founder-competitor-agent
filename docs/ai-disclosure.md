# AI Disclosure

The running list for the Devpost AI Disclosure Statement (`docs/submission/ai-disclosure.md`). Add every runtime service, model and library here when code starts using it. Every runtime service must be free with no card (`RULES.md`). Free limits were read on 2026-11-22 and are unverified unless a source is given; recheck before the submission.

## Runtime services

Code tries each chain in order and moves on after an error or a used-up quota. Every switch of the main agent, of a follow-up, of search and of fetching is written to the server log and stored with the run (`provider_switches`; a follow-up's switches go with the run it asks about), so it can be reported here. One exception: an evaluator agent's LLM switch is not stored with the run and not in our log. It moves down the same chain, but Hermes builds the evaluator agent without our status callback, so the switch appears only in Hermes' own `Fallback activated` log line, at INFO level (WARNING when the provider refused for billing), and the default server logging shows only WARNING and above. Keys live only in the server's environment.

Scope gate (`scope_gate.py`, ADR 0010): one plain model request per new run, before any web search, asks whether the description is an AI agent product. It uses the same LLM chain and models as the agents, is paced and counted in usage like them; a link that fails is logged as a warning, not stored as a switch.

Usage per run is recorded (#43), for the usage estimate in the AI Disclosure Statement: model requests and tokens (input and output) per model, as each reply reports them (so a fallback model that answered is the one counted), tool calls per tool, web searches, pages fetched (and through Scrapfly), Wayback copies, NLI checks, exchange-rate calls, and the run's time. A follow-up's model calls count to its run. It is stored per run in Postgres (`run_usage`, `src/pricing_agent/usage.py`), returned as `usage` by `GET /api/runs/{id}`, and shown on the run page in the folded "Usage" card under the run's progress.

| Need | Order | Service | Free tier | Key variable | Notes |
|---|---|---|---|---|---|
| LLM | 1 | [NVIDIA API catalog](https://build.nvidia.com/) through the custom endpoint: `https://integrate.api.nvidia.com/v1`, `nvidia/nemotron-3.5-super-vl-120b-a12b` (open-weight, mixture of experts: 120B parameters, 12B active) | No credits and no card: rate-limited trial use for prototyping and testing (about 40 requests/min, unofficial); see below | `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | The team's first endpoint since 2026-12-04 (#37). Any other free OpenAI-compatible endpoint can take its place |
| LLM | 2 | [Groq](https://console.groq.com/docs/rate-limits), `openai/gpt-oss-120b` (open-weight) | Free plan exists; per-model limits are shown only in the account (the docs table is the Developer plan: 30 requests/min, 1K/day) | `GROQ_API_KEY`, `GROQ_MODEL` | 429 when rate-limited |
| LLM | 3 | [OpenRouter](https://openrouter.ai/docs/api-reference/limits) `:free` models; default `nvidia/nemotron-3-ultra-550b-a55b:free` | 20 requests/min, 50/day without buying credits | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | The app refuses a model without `:free`. Buying credits would break the rules |
| Search | 1 | [Tavily](https://docs.tavily.com/documentation/api-credits), basic search, AI answer off | 1,000 credits/month, no card; 1 credit per basic search | `TAVILY_API_KEY` | 432/433 mean the credits are used up |
| Search | 2 | Hermes keyless search (rotates the anonymous free tiers of Exa, Parallel, Firecrawl, Keenable) | No key; limits unpublished | none | Built into Hermes Agent |
| Fetch | 1 | Plain HTTP fetch from our server | Free | none | Follows robots.txt; never logs in |
| Fetch | 2 | [Scrapfly](https://scrapfly.io/pricing), anti-bot mode, only after a bot check | Official public page checked 2026-12-13: 1,000 free credits on signup, no card. Renewal and the effective bot-check request count are not confirmed | `SCRAPFLY_API_KEY` | Gets past bot checks: declare in Responsible AI too (ADR 0004). Treat the free allowance as finite unless the signed-in account or current terms prove renewal |
| NLI | 1 (no fallback) | [`cross-encoder/nli-deberta-v3-small`](https://huggingface.co/cross-encoder/nli-deberta-v3-small), open-weight, Apache-2.0, in its 8-bit ONNX form ([`Xenova/nli-deberta-v3-small`](https://huggingface.co/Xenova/nli-deberta-v3-small), `onnx/model_uint8.onnx`, pinned commit), served by our own `nli_server.py` in the Hugging Face text-classification format | Our own service on a free host with no card (#16: a second free service apart from the app, since together they pass 512 MB) | `NLI_URL`, `NLI_API_KEY` (optional; the service refuses scoring without it when set) | Code: `HttpNLI` in `providers.py`, `nli_server.py`, `nli.Dockerfile`. Without `NLI_URL` no claim can be verified. No automatic switch. The app wakes it when a run starts |
| Database | | Neon Postgres, free tier | 1 GB, 100 compute-hours/month, no card | `DATABASE_URL` | No automatic switch |
| Hosting | | [Render](https://render.com/docs/free) free web services: the app (`Dockerfile`) and the NLI service (`nli.Dockerfile`) | 750 instance hours/month per workspace; a service sleeps after 15 min idle and takes about a minute to wake. 512 MB RAM and no card are unverified (third-party sources, 2026-12-05) | none | Chosen 2026-12-05 (#16): free Hugging Face Docker Spaces need billing. No run limit on the demo: `RUNS_PER_VISITOR_PER_DAY` stays unset |
| Archived copies | 1 (no fallback) | [Wayback Machine availability API](https://archive.org/help/wayback_api.php) (Internet Archive) | Free, no key, no card; rate limits unpublished | `WAYBACK_URL` (optional; `off` turns it off) | Used only when a competitor's own page cannot be read (not when its robots.txt says no). A claim from the copy stays unknown, with the old value and date |
| Exchange rates | 1 (no fallback) | [Frankfurter](https://frankfurter.dev/) (European Central Bank reference rates) | Free, no key, no card | `RATES_URL` (optional; `off` turns it off) | Used only when the founder shows unit prices in another currency: fetched once per run and stored with it. When it fails, figures stay in their own currency with a note. The evidence matrix never converts |

### NVIDIA API catalog: the first endpoint (checked 2026-11-22, updated 2026-12-04)

- NVIDIA's own docs say Developer Program members "have free access to NIM API endpoints for prototyping", and that this access "is for prototyping, research, development and testing purposes only" ([NIM API docs](https://docs.api.nvidia.com/nim/docs/product)). They do not say whether a card is needed or whether access ends.
- An NVIDIA staff reply on the developer forum (2024) calls the catalog "a trial experience of NVIDIA NIM limited to 5000 free API credits", 1,000 at sign-up ([forum](https://forums.developer.nvidia.com/t/api-credits-for-build-nvidia-com/306633)). A one-off trial would break `RULES.md`, as ScrapingBee did.
- Third-party guides from 2026 (for example [this one](https://pasqualepillitteri.it/en/news/1621/nvidia-build-free-api-100-ai-models-2026)) say usage is now rate-limited (about 40 requests/min, unverified) instead of credit-metered. No official page confirms this.
- Update, 2026-12-04: NVIDIA forum staff wrote in September 2025: "We no longer use a credit-based system for build.nvidia.com". Trial use is now limited by rate (per model, unpublished; the account page shows it) and not by credits or time ([forum](https://forums.developer.nvidia.com/t/request-more-4-000-credits-option-on-build-nvidia-com/344567)). The team's account shows no credit balance, and no card was asked for. The terms still limit it to prototyping, research, development and testing, which a hackathon demo is.
- So the team uses it as the first endpoint (`LLM_BASE_URL=https://integrate.api.nvidia.com/v1`, `LLM_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b`). `openai/gpt-oss-120b` is no longer served there (HTTP 410, end of life 2026-09-03). The code's default chain without `LLM_BASE_URL` is unchanged.
- Rejected: Cerebras, because sign-up needs a card and its $5 credit expires after 30 days.

## Environment variables

Every variable the app reads at start (`src/pricing_agent/settings.py`, `provider_config.py`). An empty value counts as unset.

| Variable | Required? | Purpose |
|---|---|---|
| `DATABASE_URL` | Yes | Postgres connection string |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | One LLM is required | LLM 1: any free OpenAI-compatible endpoint. Used only when all three are set |
| `LLM_NAME` | No | Name shown for LLM 1 in usage and provider switches. Default `LLM` |
| `GROQ_API_KEY` | One LLM is required | LLM 2: Groq |
| `GROQ_MODEL` | No | Groq model. Default `openai/gpt-oss-120b` |
| `OPENROUTER_API_KEY` | One LLM is required | LLM 3: OpenRouter |
| `OPENROUTER_MODEL` | No | OpenRouter model. Must end in `:free`. Default `nvidia/nemotron-3-ultra-550b-a55b:free` |
| `NLI_URL` | No, but without it no claim can be verified | The NLI service |
| `NLI_API_KEY` | No | Key sent to the NLI service. Must match the service's own |
| `TAVILY_API_KEY` | No | Search 1: Tavily |
| `KEYLESS_SEARCH` | No | `off` turns off Hermes' keyless search. Default on |
| `SCRAPFLY_API_KEY` | No | Fetch 2: Scrapfly, once per bot check |
| `WAYBACK_URL` | No | Wayback Machine endpoint. `off` turns it off. Default on |
| `RATES_URL` | No | Exchange-rate endpoint. `off` turns it off. Default on |
| `FETCH_FIXTURE_DIR` | No | A folder of saved pages instead of live fetching |
| `SECURE_COOKIES` | No | `1` when the site is served over HTTPS |
| `RUNS_PER_VISITOR_PER_DAY` | No | Runs one visitor may start in 24 hours. Unset: no limit |
| `VISITOR_HASH_SECRET` | No | Secret for hashing visitors' addresses. Unset: a random one per start |
| `LLM_REQUESTS_PER_MINUTE` | No | Model requests per minute per provider. Default 20 |
| `MAX_EVALUATORS` | No | Evaluator agents running at once. Default 3 |
| `MAX_COMPETITOR_WORKERS` | No | Confirmed competitors searched at once. Default 3 |
| `PREFLIGHT_CANDIDATES` | No | `off` disables proposal-time candidate link checks and the one bounded automatic expansion. Default on |
| `HERMES_HOME` | No | Hermes' working folder. Default `.hermes-home` |
| `WEB_DIST` | No | The built frontend. Default `web/dist` |

The NLI service (`nli_server.py`) reads its own: `NLI_API_KEY`, `HOST` (default `127.0.0.1`), `PORT` (default `8765`) and `NLI_MODEL_DIR`.

## Submission measurement

Devpost requires an estimate of tokens or calls per run. The application records the exact model requests,
input/output tokens and tool calls for each run in its Usage card. Three deployed operational smoke runs using
official Tidio, Callin.io and Rasa pricing pages provide the measured median below. The workloads differ, so
this is not an accuracy, time-saved or controlled concurrency result, or a substitute for the team's final
timed demo run. Raw evidence is listed in `docs/performance.md`.

| Measurement | Final value |
|---|---:|
| Main/evaluator/follow-up model requests | 52 median |
| Input tokens | 75,897 median |
| Output tokens | 23,649 median |
| Web searches | 0 |
| Pages fetched directly / through Scrapfly / from Wayback | 1 / 0 / 0 |
| NLI checks | 21 median |
| Total run time, including founder review | `[TEAM INPUT]` |

The smoke runner supplied an already chosen pricing URL, so the 404.7-second median wall time does not include
the normal competitor-confirmation checkpoint or a founder's review. The final human-timed field therefore
remains deliberately unfilled. Median tool calls were 77; none of the three runs switched providers.

Scrapfly is not a neutral transport detail: its anti-bot mode can use browser/proxy infrastructure to pass a
public site's bot challenge. It is invoked only after ordinary access hits a bot check, never logs in, remains
subject to `robots.txt`, is counted in run usage, and falls back to an `unknown` result when access or free quota
is unavailable. The terms, privacy and failure implications are disclosed in
`docs/submission/responsible-ai.md`.

## Libraries used at runtime

| Library | Licence | Use |
|---|---|---|
| Hermes Agent (Nous Research), commit `a3b993b9`, fetched by `scripts/fetch_hermes.py`, unchanged | MIT | The agents, the LLM fallback chain, keyless search. Always called with our own free models |
| FastAPI, Uvicorn | MIT, BSD-3 | Web app |
| psycopg | LGPL-3.0 | Postgres driver |
| httpx | BSD-3 | Plain fetch, Scrapfly and Tavily calls |
| markdownify | MIT | Saved pages: HTML to Markdown with tables kept |
| ONNX Runtime, Hugging Face Tokenizers, huggingface_hub, NumPy | MIT, Apache-2.0, Apache-2.0, BSD-3 | The NLI service only (`nli_server.py`, `nli-requirements.txt`): run the model on a CPU without PyTorch, and download it once |
| Beautiful Soup 4 | MIT | Saved pages: drop scripts, styles and images before cleaning |
| htmldate (Adrien Barbaresi) | Apache-2.0 | The date a page says it was updated, from its markup only, for the outdated and conflicting rules |
| price-parser (Zyte) | BSD-3-Clause | Amount and currency read from a claim's value exactly as shown, never converted |
| sse-starlette | BSD-3-Clause | Streams the live progress of a run to the browser over SSE, with keepalive pings |

## Frontend libraries, components and fonts

| Library | Licence | Use |
|---|---|---|
| React, React DOM | MIT | UI |
| Vite | MIT | Dev server and build |
| Tailwind CSS 4, tw-animate-css | MIT | Styling and enter/exit animations |
| shadcn/ui (new-york style, copied into `web/src/components/ui/`) | MIT | Button, Input, Textarea, Dialog, DropdownMenu |
| Radix UI (`radix-ui`) | MIT | Accessible primitives under the shadcn components |
| class-variance-authority, clsx, tailwind-merge | Apache-2.0, MIT, MIT | Class name helpers used by shadcn |
| Lucide (`lucide-react`) | ISC | Icons |
| react-markdown, remark-gfm | MIT, MIT | Follow-up answers as safe markdown (bold, lists, tables); raw HTML is never rendered |
| Public Sans, JetBrains Mono (via Fontsource, self-hosted) | OFL-1.1 | UI font and data font |

The two agent avatars on the run page are our own inline SVG, drawn in code.

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| [DeepNLP/AI-Agent-Marketplace-Index](https://huggingface.co/datasets/DeepNLP/AI-Agent-Marketplace-Index) (revision `1841a45c`) | MIT | Used during the submission period for the company directory's candidates. The directory was removed on 2026-12-14 (ADR 0007); the shipped app no longer uses it |
| [DeepNLP/ai-agent-directory](https://huggingface.co/datasets/DeepNLP/ai-agent-directory) (revision `7d4b772b`) | MIT | Checked during the submission period; no rows used |
| [AVeriTeC](https://fever.ai/dataset/averitec.html), public development split and frozen knowledge store pinned in `evaluation/averitec/sources.json` | CC BY-NC 4.0 | Established offline benchmark for web-evidence retrieval and four-way claim verification; adapter and deterministic subset are implemented, but no system score exists yet |
| [FinDER](https://huggingface.co/datasets/Linq-AI-Research/FinDER), pinned in `evaluation/finder/sources.json` | CC BY-NC 4.0 | Offline component diagnostic for financial retrieval and grounded numeric answers; no system score exists yet |
| [BrowseComp-Plus](https://github.com/texttron/BrowseComp-Plus), queries and fixed corpus pinned in `evaluation/browsecomp-plus/sources.json` | MIT | Offline component diagnostic for fixed-corpus search, ranking and citations; no system score exists yet |
| [Fin-Fact](https://github.com/IIT-DM/Fin-Fact), pinned in `evaluation/finfact/sources.json` | MIT | Offline text-verification and safe-abstention diagnostic; small-sample results are in `docs/evaluation.md` |

No price comes from a dataset. Each dataset keeps its own licence; this repository does not relicense any of them, and
AVeriTeC and FinDER are non-commercial.

## AI tools used to build the project

| Tool | Plan | Use |
|---|---|---|
| Claude Code (Anthropic), in VS Code | Claude Pro | Wrote most of the code, tests and docs with the team, who reviewed and decided |
| Codex (OpenAI), desktop coding agent | `[TEAM INPUT: account plan]` | Parallel implementation, tests, repository review, benchmark research and submission-document drafts; the team reviews and decides |
| Kokoro-82M (Apache-2.0) through kokoro-onnx (MIT) | Open-weight, run on our own computer | The computer voice in the demo video: a mix of its voices `af_bella` (70%) and `af_heart` (30%) |

Claude Code also recorded the demo video with Playwright and edited it with FFmpeg and Pillow.

These tools are not part of the running agent.

## Made before the submission period

Before 2026-11-16 we wrote only planning documents (problem statement, glossary, decision records in `docs/`), project rules (`CLAUDE.md`, `RULES.md`), AI tool settings (`.claude/`) and one throwaway prototype (`prototypes/`). No product code.
