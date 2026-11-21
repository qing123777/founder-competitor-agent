# Design Notes

Ideas to revisit after the metrics are set. Sections marked decided are settled; the rest are candidates.

## Evaluator agent (decided 2026-11-21: one component)

The checker and the evaluator agent are one component, the evaluator agent (decided 2026-11-21). It is a Hermes subagent with its own LLM and its own context window, so it does not inherit the main agent's reasoning and is less prone to confirmation bias (decided 2026-11-21). It can search on its own.

Loop limit (decided 2026-11-21, so the agents never pass a claim back and forth forever): when the evaluator agent finds evidence against a claim, it sends that evidence to the main agent. The main agent searches once more, and then the loop stops for that claim. The limit is enforced in Python code, not by telling the agents in a prompt, because an agent may not follow an instruction (decided 2026-11-21). The code wraps the delegation tool with a counter per claim: after the evaluator agent sends a claim back once, the main agent gets one more search for it, and further calls for that claim are refused. A new claim, such as one from a new question by the founder, gets its own counter. Then code sets the label.

Run limits, also in code (decided 2026-11-21, numbers untested): at most 10 minutes and 100 tool calls per run. When either is reached, the agent returns what it has, and each unfinished claim is unknown with the reason "time limit reached". Record run time and tool calls per run; until measured, the numbers are a known limit.

Models: in the first version both agents use the same model. Then compare on the golden set: same model for both, against two open-weight models from different families (decided 2026-11-21). Evidence so far, unverified preprints: [LLMs as a Jury](https://arxiv.org/html/2607.10139) reports that independently trained models make errors that are less correlated (error correlation 0.47 across families, 0.52 within one family, 0.68 when resampling one model). Its setup is voting, not cross-checking, so it only partly fits ours.

Delegation: at implementation, try the async (non-blocking) version of Hermes delegation, and test in a sandbox that two tasks really run at the same time (decided 2026-11-21).

Sandbox result (2026-11-21, Hermes commit `a3b993b`, real `AIAgent` and `delegate_task`, scripted fake model, no API key): it works. Two child tasks of 5 seconds each overlapped and took 5.02 seconds in total, and the parent made another tool call and finished its turn before they ended. Facts from the code, which correct the third-party write-ups:
- There is only one tool, `delegate_task` (actions `spawn`, `list`, `steer`, `stop`, `continue`). There is no `delegate_task_async` or `check_task`, and `background=true` is deprecated and ignored. Top-level delegation always runs in the background.
- Results are pushed back to the parent as a new turn after the children finish; the parent cannot poll or collect them mid-turn.
- It falls back to blocking in a one-shot CLI run, cron, a stateless HTTP server, or when the pool is full (`delegation.max_concurrent_children`, default 10). This matters at three stages: when designing how the web app calls Hermes (a long-running process, not one per request), in tests (run them in the same mode as the deployed app, or they may pass while blocking), and at deploy. When development reaches the web app or deploy, raise this first and ask the user any open questions (decided 2026-11-21).
- Children cannot use `clarify` or delegate further, so every question to the founder comes from the main agent.
- The per-claim counter must also count `steer` and `continue`, not only `spawn`.
- Install needs Python 3.14 and `uv sync --frozen`; a plain install failed on a pinned-version clash.

It checks every claim, not only conflicting ones. After the main agent finds a claim, the evaluator agent does two jobs:

1. **Support check**: code confirms the quote is really on the page. Then an NLI model (natural language inference: does this quote support this claim?) checks the meaning, so the same fact in different words still counts. Open-weight, from Hugging Face; which model is not decided.
2. **Cross-check**: fixed rules, not a model, decide when to look for another source.

| Claim | Cross-check |
|---|---|
| From the official pricing page, and the quote supports it | None |
| Only the company says it | None; label company-claimed |
| Third-party source only, sources conflict, or the page will not open | Look for another source. If none settles it, follow the fallback in `docs/features.md` |
| Source date is old or missing | Look for a newer source |

Compare these cross-check rules with cross-checking every claim, on the golden set. Keep the rules if each label's scores stay about the same. Set the threshold once baselines exist.

The NLI model can also compare two sources: do they say the same thing in different words, or do they conflict?

### How labels are set (to be tested)

Compare three ways on the golden set, and keep the one that scores best:

1. Code applies the label rules.
2. Code applies the rules, and a System 1 decision model (candidate: Laya, see below) makes the hard calls, such as whether a source can settle that kind of fact.
3. An LLM is given the label rules and their definitions, and labels each claim.

### System 1 decision model (candidate, added 2026-11-21)

The user's idea: a fast System 1 decision model, like Jev, could be one component, maybe inside the evaluator agent. Jev itself is closed, so it cannot run at runtime. Open-weight candidates, all unverified (from one web search, 2026-11-21):

- [DM-JEPA 1.5](https://huggingface.co/DangerLabs/dm-jepa-1.5) (Danger Labs): about 94M parameters, own "Open-Weights" licence; check the terms. Its benchmark scores are self-reported, and its page conflicts with the [1.1 page](https://huggingface.co/DangerLabs/DM-JEPA).
- "system-one" (MIT) and the Decision 2.0 family (Apache 2.0): no link yet.
- [Laya](https://huggingface.co/convaiinnovations/laya) (convaiinnovations, the user's pick to look at): Apache 2.0, English checkpoint 421M parameters, 512-token context. It scores a text or JSON state against yes/no, choice or score questions and returns probabilities. Its card says it is a base to fine-tune, not a zero-shot decision engine; its speed and scores are self-reported. Many other Hugging Face repos share the name, so check the owner.

To read before choosing: [To Jev or Not to Jev: When Can System-1 Decision Models Replace LLM Judges?](https://arxiv.org/pdf/2611.00505) and the [perturbation audit](https://arxiv.org/pdf/2611.12521). Compare against the NLI model on the golden set before adding it.

## Search

Choosing competitors (decided 2026-11-21): the founder describes their product. The main agent proposes up to 5 competitors from the knowledge base and from search. The founder confirms or edits the list before any price search. This counts as one direction question.

Search rounds (decided 2026-11-21): the main agent decides when it has enough, but code caps it at 3 rounds per claim. Then the claim is unknown. This cap is separate from the one extra search after the evaluator agent sends a claim back. The 3 is untested: compare 1-4 rounds on the golden set.

Search API: the deployed demo uses the team's own free-tier key, kept on the server, so judges need no key. Provider: see Runtime services below.

## Knowledge base

A teammate's idea, added 2026-11-17. A shared store of basics on AI agent companies, used by the main agent and the evaluator agent, so search goes after deeper, specific facts. Its facts still need a source and a date, like any claim.

Decided 2026-11-21:
- Its facts can enter the evidence matrix as claims, with source and date (M2, option B).
- Basic facts only: what each company does, its website, pricing page and About page URLs, and pricing unit. Prices are not stored; search reads them live each run.
- Fixed: the agents only read it during a run.
- Its facts come only from pricing pages and About pages, so it follows the saved-pages rule (M3, 2026-11-21).
- Postgres, no vectors in the first version. The data is short rows, so no chunking or embedding. Add pgvector and an open-weight embedding model only if long text goes in later.
- Start from existing datasets (candidates, unverified: [DeepNLP AI-Agent-Marketplace-Index](https://huggingface.co/datasets/DeepNLP/AI-Agent-Marketplace-Index/tree/main), [Meo-Advisors ai-platforms-catalog](https://huggingface.co/datasets/Meo-Advisors/ai-platforms-catalog), [Gravity CSVs](https://gravity.fast/data/ai-agent-pricing-changes/)). No found dataset lists AI agent companies with their pricing pages.

- Hosting: a free hosted Postgres first (Neon is the pick, see Runtime services; Supabase pauses when idle), with a seed file in the repo to rebuild it. If that fails, judges run it locally with Docker.
- Before seeding, run the evaluator agent once over every row from the datasets, against each company's pricing or About page, and keep the date. The team still checks each dataset's licence.

Constraint on the whole stack: once deployed, judges must reach it easily and for free, within the rules (no paid AI models).

Not decided: a market-overview layer (common pricing units, company categories).

## Evaluator agent in parallel

The evaluator agent checks claims while search keeps going, instead of after it ends. Try it at implementation with Hermes async delegation (see Delegation above; the sandbox showed tasks overlap). Keep it if the measured run time drops and golden-set scores do not.

## Stack (for now)

Added 2026-11-17. Decided 2026-11-21: build the agents with [Hermes Agent](https://hermes-agent.nousresearch.com/) (Nous Research, MIT licence). Its delegation was checked in a sandbox (see Delegation above). Models and services: see Runtime services below. Both must be declared in the AI Disclosure, and the models must stay open-weight or free tier.

## Runtime services (candidates, researched 2026-11-21, not decided)

Recommended picks from one research pass. Items marked unverified were not found on an official page.

| Need | Pick | Free limits | Fallback | Watch out |
|---|---|---|---|---|
| LLM | [NVIDIA API catalog](https://build.nvidia.com/models), Nemotron 3 Ultra (tool calling, 1M context) | Not published; about 40 requests/min, no time limit (unverified, forum) | [OpenRouter `:free`](https://openrouter.ai/docs/api-reference/limits): 50 requests/day without buying credits; buying credits for more would break the rules. [Groq](https://console.groq.com/docs/rate-limits) gpt-oss-120b | NVIDIA's terms say "prototyping, research, development and testing purposes only"; the user judged on 2026-11-21 that a hackathon demo fits. Licence name differs between sources. Hugging Face Inference Providers is out: no free monthly credits |
| Search | [Tavily](https://docs.tavily.com/documentation/api-credits), with its AI answer turned off | 1,000 credits/month, no card | [Serper](https://serper.dev/): 2,500 queries (one-off or monthly unverified). [Brave](https://brave.com/search/api/) needs a card | 1,000/month may not last through judging; cache results and limit runs per visitor |
| Blocked pages | Plain fetch first; if blocked, [Scrapfly](https://scrapfly.io/pricing) free tier | 1,000 credits/month, renews; about 40 stealth pages/month (unverified) | [Firecrawl](https://www.firecrawl.dev/pricing), [Jina Reader](https://jina.ai/reader/) (does not get past bot checks) | Replaces ScrapingBee (ADR 0004) if confirmed. Follow robots.txt and site terms; log each fetch; use saved snapshots in the demo |
| NLI model | [MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli](https://huggingface.co/MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli) | Open-weight, MIT, 0.2B, runs on CPU | The large version (0.4B, ANLI 0.702 against 0.579; slower) | Scores are self-reported on the model card |
| Postgres | [Neon](https://neon.com/pricing) | 1 GB, 100 compute-hours/month, no card; scales to zero after 5 idle minutes and wakes on the next query | — | [Supabase](https://supabase.com/pricing) pauses a free project after a week idle, which would break the demo during judging |

Key expiry: OpenRouter keys can be set to expire; for the others it is unverified.

## Conversation

Support only five kinds of messages:

- Asking about the founder's product and customers before the run, with no search.
- Asking about direction during the search, only when the answer changes what gets searched. The agent decides how many to ask, from 0 up to 3 per run (decided 2026-11-16, backed by "Direction question limit" in `docs/research-summary.md`). Record the count per run. Untested in our domain.
- Asking the founder for a usage number a comparable bill needs. These do not count toward the 3 direction questions.
- Follow-up questions on results, using collected evidence first.
- Off-topic messages, with a short reply that returns to the task.

## Saved pages (decided)

Applies to every page the agent or the team saves, at runtime and in the golden set. Save only pricing pages and About pages. Pricing pages include third-party pages that state a competitor's price, such as a review site, and old snapshots of a pricing page (decided 2026-11-16). Remove people's names and email addresses before saving, because the rules forbid third-party personal data without a legal basis.

## Later, if time allows

- A line in the comparable bill for what a human doing the same work would cost, since buyers compare AI agents with hiring. Not in the first version.

## Golden set


- Include all four failures from `docs/problem-statement.md`, plus normal correct cases.
- Include comparable bill cases with hand-worked answers: mixed pricing units, a conflicting price, and an unknown price.
- Include one case where most claims are company-claimed or unknown.
- Later version: decisions with planted flaws for the debate test.
- Use saved copies of pages, because live prices change.
- Keep it small. AI can draft questions and find material. A team member must confirm the answers.
- Planted traps in saved pages give answers we control.
