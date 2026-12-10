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

## First deployed smoke measurement

One post-deploy smoke run was recorded on 2026-12-10 against app revision `f604cd1`, using Tidio's official
pricing page for an AI customer-support-agent description. It completed successfully in 441.9 seconds, produced
its first claim after 218.5 seconds and finished with 25 claims. It used 52 model calls, 77 tool calls and 23 NLI
checks, with no direction question, provider switch, limit hit or run error. The raw report is
`evaluation/results/performance-main-f604cd1.json`.

This is one operational smoke measurement, not an accuracy result or a representative latency distribution.
The page's claims have not been human-confirmed. Run at least three controlled cases before changing concurrency
or presenting a median in the submission.
