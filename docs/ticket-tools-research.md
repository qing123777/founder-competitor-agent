# Existing tools per ticket (researched 2026-11-22)

One research pass by a subagent before building tickets #3-#16. "Verified" means checked on an official page, GitHub/PyPI/npm/HF, or in `vendor/hermes-agent` on 2026-11-22. Recheck free limits before relying on them. Picks are candidates, not decisions.

## Warnings first
- Hugging Face Gradio and Docker Spaces now need PRO; free accounts get Static Spaces or up to 2 ZeroGPU Gradio Spaces (verified). HF Inference Providers give free accounts no monthly credits (verified). So the NLI model must run on our own server.
- Brave Search API asks for a card (verified): out. Koyeb's pricing lists no free compute instance: out. Fly.io and Cloud Run need a card; Railway is a 30-day trial.
- Render free: 512 MB RAM, sleeps after 15 idle minutes, about 1 minute to wake (verified). Whether it asks for a card: sources conflict. 512 MB may not fit Hermes plus an NLI model.

## By ticket
| Ticket | Picks | Pitfalls |
|---|---|---|
| #3 Citation panel | CSS Custom Highlight API (browser native); `GoogleChromeLabs/text-fragments-polyfill` fragment generator (Apache-2.0); `react-resizable-panels` or Radix Dialog (MIT) | Text fragments match the first hit only, ignore case, and must start and end inside one block (quotes across table cells may fail); `-` must be percent-encoded; mark.js is unmaintained since 2018 |
| #4 Support check | `cross-encoder/nli-deberta-v3-small` (Apache-2.0, ONNX) on `onnxruntime` (MIT), on CPU; or `vectara/hallucination_evaluation_model` (Apache-2.0, needs `trust_remote_code`, heavier); `RapidFuzz` (MIT) for quote-on-page; Hermes `delegate_task` for the evaluator agent | NLI is weak on numbers ($29/month vs $290/year): compare amounts in code; send only the quote (512-token limit); normalise non-breaking spaces, curly quotes and Markdown table pipes before matching; `Bespoke-MiniCheck-7B` lists no licence |
| #5 Labels | `htmldate` (Apache-2.0) for page dates; `price-parser` (Zyte, BSD-3) for amount and currency; Wayback Machine availability API (no key) for archived copies | |
| #6 Cross-check | Hermes `delegate_task` actions `spawn`/`steer`/`continue` exist (verified) | No ready-made tool for the rules |
| #7 Plan includes | `price-parser`; `@tanstack/react-table` (MIT) for the matrix | |
| #8 Run limits | Hermes `max_iterations` / `IterationBudget` | Each subagent has its own budget (default 50), so count the 100 tool calls in our own layer |
| #9 Providers | Search: Tavily (1,000 credits/month, no card); Hermes keyless search rotating Exa, Parallel, Firecrawl, Keenable. Fetch: Scrapfly (1,000 credits/month, renews); Jina Reader keyless (20 RPM). Cleaning: `markdownify` or `html-to-markdown` (MIT, keep tables). LLM: Groq gpt-oss-120b (free numbers unverified); OpenRouter `:free` (20 RPM, 50/day) | Keyless Exa needs direct IPv4 and has unpublished 429 limits; `ddgs` is often rate-limited from datacenter IPs (unverified); Scrapfly JS rendering +5 credits and residential IPs 25 credits, so about 40 bot-checked pages a month; Jina's free-key 10M tokens look one-off: use keyless only; trafilatura may drop div-based pricing cards; html2text is GPL-3.0; Hermes `web_extract` returns Markdown only, no raw HTML |
| #10 Knowledge base | `DeepNLP/AI-Agent-Marketplace-Index` (MIT): name, website, field, tags; `DeepNLP/ai-agent-directory` (MIT) | Quality unverified, so the evaluator agent checks every row; do not import price fields; `Meo-Advisors/ai-platforms-catalog` is CC-BY-NC and `e2b-dev/awesome-ai-agents` has an "Other" licence: avoid |
| #11 Competitor proposal | Hermes `web_search` plus the knowledge base | |
| #12 Direction questions | Hermes `clarify` tool: up to 4 choices and the UI adds "Other" | It adds "(Recommended)" to the first option, which may clash with the no-recommendation rule; it can ask up to 5 at once, so count 3 per run in code |
| #13 Live progress | Hermes `api_server` SSE; `sse-starlette` (BSD-3); AG-UI protocol event types (MIT) | `@microsoft/fetch-event-source` unmaintained since 2021: use native EventSource; proxies buffer SSE, so send keepalive pings |
| #14 Checkpoint | Nothing useful found | |
| #15 Golden set | scikit-learn `classification_report` (BSD-3); promptfoo (MIT) or Inspect (MIT) for offline custom scoring | DeepEval's built-in metrics default to a paid OpenAI judge |
| #16 Deploy | Neon Free (no card, 100 CU-hours/month, 1 GB, wakes in milliseconds); `slowapi` (MIT) for per-visitor limits | slowapi keeps counts in memory by default, which a sleeping host loses: store run counts per visitor in Postgres |

## Open for the user
- Hosting: 512 MB on a free host may force the NLI model elsewhere.
- NVIDIA terms say "for prototyping, research, development and testing only"; the user judged on 2026-11-21 that a hackathon demo fits. Ask the organisers if in doubt.
