# Performance measurement

The main agent can issue `search_knowledge_base`, `search_web` and `read_page` calls in parallel. Claims are
handed to evaluator agents concurrently, capped by `MAX_EVALUATORS` (three by default), while the shared model
request pacer protects free-tier rate limits. More concurrency is not automatically faster: it can add 429s or
make the main agent wait for an evaluator slot.

Measure before changing those limits. After the intended revision reaches a dedicated deployment, run one
founder-chosen competitor page through the normal public API:

```sh
uv run python scripts/measure_deployed_run.py \
  --base-url https://evaluation-host.example \
  --product-description "AI support agent for SaaS" \
  --pricing-url https://competitor.example/pricing \
  --output evaluation/results/performance-run-1.json
```

The command consumes one normal run and never overwrites a report. It records wall time, time to the first
claim, total claims, run limits, model/tool/service usage and provider switches. It does not answer direction
questions, bypass quotas or automate the competitor-confirmation checkpoint: the explicit pricing URL is a
competitor the founder has already chosen.

Use a dedicated evaluation deployment for repeated measurements. On the public demo, each invocation consumes
one of that visitor's three daily runs. Record at least three runs per configuration, keep the product/page/model
constant, and compare medians. Tune `MAX_EVALUATORS`, model request pacing or tool batching only when the reports
show the corresponding wait or rate-limit problem.

## Deployed smoke measurements

Three successful operational smoke runs were recorded on 2026-12-10 against the deployed app using official
Tidio, Callin.io and Rasa pricing pages. All three completed without a direction question, provider switch,
limit hit or run error. These are different real pricing-page workloads, so the median describes this small
smoke sample rather than a controlled same-input benchmark.

| Company | Total time | First claim | Claims | Model calls | Tool calls | NLI checks |
|---|---:|---:|---:|---:|---:|---:|
| Tidio | 441.9 s | 218.5 s | 25 | 52 | 77 | 23 |
| Callin.io | 404.7 s | 213.6 s | 22 | 52 | 82 | 21 |
| Rasa | 51.7 s | 29.3 s | 8 | 18 | 24 | 7 |
| **Median** | **404.7 s** | **213.6 s** | **22** | **52** | **77** | **21** |

Derived end-to-end throughput (wall time includes provider, fetch, pacing and orchestration waits):

| Company | Claims/min | Model calls/min | Run tool calls/min | NLI checks/min | Accounted tokens/s |
|---|---:|---:|---:|---:|---:|
| Tidio | 3.39 | 7.06 | 10.45 | 3.12 | 226.6 |
| Callin.io | 3.26 | 7.71 | 12.16 | 3.11 | 292.8 |
| Rasa | 9.28 | 20.89 | 27.85 | 8.12 | 598.4 |

“Accounted tokens/s” divides reported input plus output tokens by total wall time; it is whole-system workload
throughput, not the model endpoint's generation speed. Time to first claim consumed 49%–57% of each run. That
front half includes page access and the first extraction/tool loop; the remainder is dominated by recording,
delegating and checking claims. The three competitors of a run are processed sequentially. Within one
competitor, independent tool calls can run together and evaluator agents run concurrently, capped at three;
model requests share the default 20-requests/minute provider pacer.

Candidate reveal is local and should be effectively immediate. The optional search expansion adds one web
discovery plus a model tool loop and is counted against the same run time, tool-call and usage records. Its
latency has not yet been measured on the deployed service.

Raw reports:

- `evaluation/results/performance-main-f604cd1.json`
- `evaluation/results/performance-callin-aa266df.json`
- `evaluation/results/performance-rasa-aa266df.json`

Two further public-demo attempts were made without quota evasion:

- Chatfuel did not return the initial `POST /api/runs` response within the client's former 30-second HTTP
  timeout. Because the server may have accepted the run, it was not retried. The profiler now defaults each
  HTTP request to 120 seconds so a sleeping free-tier service has time to respond.
- Lovable started but failed after 6.8 seconds with `PostgreSQL text fields cannot contain NUL (0x00) bytes`
  while saving the fetched page. The raw failure is in
  `evaluation/results/performance-main-f604cd1-lovable.json`; the application now removes meaningless NUL bytes
  from fetched HTML before Markdown conversion and database storage.

The successful sample is now **n=3**. Its total-time range is wide (51.7–441.9 seconds), which is expected when
pages produce different amounts of evidence. These remain operational smoke measurements, not accuracy or
time-saved results; none of their claims have been human-confirmed. Use a dedicated deployment and a fixed
input for any concurrency experiment or causal performance claim.

## Laguna XS 2.1 speed trial

The deployed primary model in the reports above is
`nvidia/nemotron-3.5-super-vl-120b-a12b` (120B total parameters, 12B active). The configured fallbacks are
Groq `openai/gpt-oss-120b`, then OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` when their keys are set.

On 2026-12-10, the recent public NVIDIA NIM probes at
[NIMStats](https://dracon.uk/ai-hub/nim/timeline) put `poolside/laguna-xs-2.1` among the fastest available text
models: roughly 1.15–3.09 seconds for the small probe replies shown in the sampled rounds. Nemotron Nano Omni
was roughly 1.69–3.63 seconds and the current Nemotron Super roughly 1.63–5.26 seconds in those same recent
rounds. These probes demonstrate endpoint availability and short-response latency, not this application's
long extraction/tool-use quality. NVIDIA describes Laguna XS 2.1 as a 33B-total, 3B-active model aimed at
agentic coding and long-horizon software-engineering work, so it is a plausible speed candidate but not an
automatic quality substitute for pricing extraction.

Try Laguna on a separate evaluation deployment by keeping the same NVIDIA endpoint and setting:

```text
LLM_MODEL=poolside/laguna-xs-2.1
LLM_NAME=NVIDIA Laguna XS 2.1 trial
LLM_REQUESTS_PER_MINUTE=20
MAX_EVALUATORS=3
```

Run the same saved page and product description at least three times on both models. Compare median total
time, first-claim time, model calls, tokens, provider switches, failures and limit hits. Then review the same
claims for citation support, missing prices, fabricated prices and tool-call correctness. Promote Laguna only
if it has no material evaluation regression and improves median total time by at least 20%. Keep pacing and
evaluator concurrency fixed during the model comparison; tune those in a later experiment so the result has
one cause.
