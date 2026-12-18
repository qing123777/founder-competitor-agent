# AI Disclosure Statement

Scout uses only open-weight models and free tiers at runtime. No paid credits or plans. The full internal list,
with environment variables and free limits, is `docs/ai-disclosure.md`.

## Models and services the agent uses

| Need | Model or service | Role in the agent | Plan |
|---|---|---|---|
| LLM, first choice | `nvidia/nemotron-3.5-super-vl-120b-a12b` via NVIDIA API catalog | Main agent, evaluator agents, follow-up answers, scope check | Open-weight; NVIDIA's free developer access |
| LLM, fallback 1 | `openai/gpt-oss-120b` via Groq | Same roles, when the first fails or hits its limit | Open-weight; Groq free plan |
| LLM, fallback 2 | `nvidia/nemotron-3-ultra-550b-a55b:free` via OpenRouter | Same roles, last fallback | OpenRouter `:free` model; the app refuses non-free models |
| Fact support check | `cross-encoder/nli-deberta-v3-small` (8-bit ONNX), our own service | Scores whether a quote supports a claim | Open-weight (Apache-2.0); free hosting |
| Web search | Tavily, then Hermes keyless search | Finds competitor candidates | Tavily free tier (1,000 credits/month); keyless needs no account |
| Page reading | Plain HTTP; Scrapfly only after a bot check | Reads public pricing pages | Free; Scrapfly free signup credits |
| Old copies | Wayback Machine API | When a competitor's page can't be read | Free, no key |
| Exchange rates | Frankfurter (ECB rates) | Only when the founder asks for another currency | Free, no key |
| Database and hosting | Neon Postgres; Render web services | Stores runs; hosts the app and the NLI service | Free tiers, no card |

## Usage per run

| Measured on one run (AI meeting notes, 3 competitors, 2026-12-16) | Value |
|---|---|
| Model calls | 53 |
| Tokens | 161k |
| Tool calls | 81 |
| Run time | 5 min 17 s |

Every run records its own model calls, tokens and tool calls, shown in the app's "Usage" card. An earlier
sample of three runs had a median of 52 model calls and about 100k tokens (75,897 in + 23,649 out;
`docs/ai-disclosure.md`). **Estimate: about 50 model calls and 100k–160k tokens per run**, the range of those
measurements; it varies with how many prices each page lists.

## AI tools used to build Scout

| Tool | Use |
|---|---|
| Claude Code (Anthropic) | Wrote most of the code, tests and documents with the team, who reviewed and decided |
| Codex (OpenAI) — ChatGPT Plus (US$20/month; development only) | Parallel implementation, tests, repository review, benchmark research and document drafts, reviewed by the team |
| Kokoro-82M (open-weight, Apache-2.0), run on our own computer with kokoro-onnx (MIT) | Demo video |

Claude Code also recorded and edited the demo video. None of these tools are part of the running app.

## Open-source components

| Component | Licence | Use |
|---|---|---|
| Hermes Agent (Nous Research), unchanged | MIT | Runs the agents, the model fallback chain and keyless search |
| FastAPI, Uvicorn, sse-starlette | MIT, BSD-3 | Web app and live progress |
| psycopg | LGPL-3.0 | Postgres driver |
| httpx, Beautiful Soup 4, markdownify | BSD-3, MIT, MIT | Reading and cleaning pages |
| htmldate, price-parser | Apache-2.0, BSD-3 | Page dates; reading amounts as shown |
| ONNX Runtime, Tokenizers, huggingface_hub, NumPy | MIT, Apache-2.0, Apache-2.0, BSD-3 | Running the NLI model on CPU |
| React, Vite, Tailwind CSS, shadcn/ui, Radix UI, Lucide, react-markdown | MIT / ISC | The web interface |
| Public Sans, JetBrains Mono | OFL-1.1 | Fonts |

Datasets used only for evaluation: Fin-Fact (MIT), AVeriTeC (CC BY-NC 4.0), FinDER (CC BY-NC 4.0),
BrowseComp-Plus (MIT). Before 2026-11-16 we wrote only planning documents and one throwaway prototype, no
product code.
