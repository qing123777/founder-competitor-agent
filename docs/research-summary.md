# Research Summary

The first sections were read on 2026-11-01; later sections give their own dates. Most sources were read as abstracts or web page summaries, not in full. Vendor claims are unverified. A feature missing from a marketing page may still exist.

## Similar products

| Product | Who it is for | Sources per claim | Conflicts, outdated, unknown | Human review | Price |
|---|---|---|---|---|---|
| [Competely](https://www.competely.ai) | Product teams and founders | Claimed for every data point | Warns data can be outdated; no labels stated | Not stated; output is called a draft | Free analysis, then $39-99/month |
| [Preuve AI](https://preuve.ai) | Founders testing ideas | Claimed for every claim | Not stated | Report says no human reads the idea | Free scan, then $59+ |
| [Analook](https://analook.com) | Founders | Claimed for every number | Not stated | Not stated | Free reports, then $5+ |
| [Klue](https://klue.com/pricing) | Sales and marketing teams | Claimed | Mentions claim validation, no detail | No review of AI output stated | Not public |
| [Crayon](https://crayon.co/pricing) | Competitive intelligence teams | Not stated | Not stated | Not stated | Not public |
| [Gemini Deep Research](https://gemini.google/overview/deep-research/) | General | Not checked | Not stated | Plan review before the run | Not checked |

ChatGPT deep research could not be read. Perplexity's citation format was not checked. Kompyte's status and pricing are unclear.

### What this means

- A sourced AI competitor table already exists and is cheap. It cannot be our main selling point.
- Possible gaps: a label per claim, comparable bills for one typical customer, no price recommendation, and an enforced human checkpoint.
- These gaps are only partly tested. See the Competely test below.

### Competely sample test

Read on 2026-11-02. [Cursor vs Windsurf](https://competely.ai/app/project/c9373472-5800-4ae1-9452-4af6f52ebf5b/analysis) was checked closely, and [Notion vs Asana](https://competely.ai/app/project/b2c46c4a-c74f-46bf-8e19-eb1af509e291/analysis) only by keyword. Two public samples are not a fair measure of the live product.

| Failure | Result in Cursor vs Windsurf |
|---|---|
| Treats marketing as fact | Partly. Many cells say "positions itself as", but Copilot's reads "The world's most widely adopted AI developer tool" with no attribution |
| Uses outdated information | Partly. History compares dated runs (May 1 and Jun 3, no year shown), but the default table has no status on cells. It shows Cursor Pro at $20, while cursor.com/pricing now lists different plans |
| Hides a conflict | Yes. Windsurf and Codeium appear as two competitors although the report says Windsurf was formerly Codeium. Reading the row by column order, their valuations are about $50M and $1.25B, with no flag |
| Pretends to know | No guess seen. "Contact sales" was kept, but empty cells show "—" with no reason |

Neither sample's default view uses a status label. Competely's own FAQ says details can be out of date, which is why citations sit under each cell, so checking stays with the reader.

## Papers

| Paper | Finding | What it means for us |
|---|---|---|
| [FActScore](https://arxiv.org/abs/2305.14251) | Scores the share of small facts supported by a source | Score per claim, not per answer |
| [SAFE](https://arxiv.org/abs/2403.18802) | An LLM with search agreed with crowd labels on about 72% of facts | People's labels can be wrong too, so review them carefully |
| [SealQA](https://arxiv.org/abs/2506.01062) | With conflicting or noisy results, o3 reached 17.1% on Seal-0; more compute did not reliably help | Conflicts are hard, so measure them separately |
| [FreshLLMs](https://arxiv.org/abs/2310.03214) | Models struggle with fast-changing facts | Keep a date on each claim |
| [ConflictingQA](https://arxiv.org/abs/2402.11782) | Models rely on how relevant a page looks, and ignore style and citations | Use code rules for source type |
| [CRAG](https://arxiv.org/abs/2406.04744) | Tracks hallucinated answers and missing answers | Count made-up prices and wrongly labelled unknowns |
| [BrowseComp-Plus](https://arxiv.org/abs/2508.06600) | Live search APIs hurt fairness and reproducibility; a fixed corpus helps | Test on saved pages |
| [AVeriTeC](https://proceedings.neurips.cc/paper_files/paper/2023/hash/cd86a30526cd1aff61d6f89f107634e4-Abstract.html) | Reports kappa 0.619 on verdicts | Expect some fuzzy labels |

"Zerong et al. (2025)" and "Maune (2026)" could not be found. Do not cite them without a URL or DOI.

No paper on search stopping rules was found, so our limit of 3 rounds (untested) must be tested.

### Direction question limit

Read on 2026-11-16 by hand (abstracts and one prompt file).

| Source | Finding | Use for us |
|---|---|---|
| [Ask Less, Ask Better](https://arxiv.org/abs/2610.24411) | Across 8 LLMs and 4 customer-service domains, limiting agents to 1-3 questions cut user-attention cost by 36-73% and kept 86-94% of the reward from unlimited questions | Supports a limit of 3. Different domain, so still test it |
| [InteractComp](https://arxiv.org/abs/2510.24668) | Search agents rarely ask when a query is ambiguous: best model 13.73% against 71.50% with full context. Forced questions help a lot | Agents ask too little, not too much |
| [open_deep_research](https://github.com/langchain-ai/open_deep_research) prompt | Asks a clarifying question only if needed; after one, "almost always" asks no more | A popular open agent uses about 1 |

OpenAI, Gemini, Perplexity and Claude research tools publish no question limit.

## AI debate with a human judge

Read on 2026-11-04 by research subagents, and not rechecked by hand. Many sources were read in part or as abstracts. Vendor and README claims are unverified. No study was found of founders judging their own business decision, so all of this applies only by analogy.

### Research

| Source | Set-up | Finding |
|---|---|---|
| [Michael 2023](https://arxiv.org/html/2311.08702) | Humans or GPT-4 debate; human judges | Human debaters 84% against consultancy 74%. AI debaters 78% against 80%, no significant difference |
| [Khan 2024](https://arxiv.org/html/2402.06782v4) | LLM debaters, three rounds, quotes tagged verified or unverified | Human judges 88%, consultancy 78%, baseline 60%. Judge questions did not help. Wrong-side debaters often concede. One reading-comprehension domain |
| [Kenton 2024](https://arxiv.org/html/2407.04622) | LLM judges only | Debate beat consultancy; mixed against direct answers |
| [Parrish 2022](https://ar5iv.labs.arxiv.org/html/2210.10860) | Human writers, two turns | 74.8% without arguments, 72.8% with; no significant effects |
| [Rahman 2025](https://arxiv.org/html/2506.02175v2) | Two GPT-4o, three rounds, COVID claims | 70.1% against consultancy 60.0% |
| [Zhang 2025](https://arxiv.org/abs/2502.08788) | Multi-agent debate | Often fails to beat single-agent baselines |
| [Han 2026](https://arxiv.org/abs/2608.04166) | One antagonistic agent, 45 design students (abstract only) | Reconsidered more and improved proposals, against self-reflection. Closest to our case |
| [Ma 2024](https://ar5iv.labs.arxiv.org/html/2403.01791) | Devil's advocate, N=140 | An always-critical advocate raised under-reliance when the AI performed well |
| [MoD Red Teaming Handbook](https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/1027158/20210625-Red_Teaming_Handbook.pdf) | Human practice | Lip-service devil's advocacy can add confidence in a flawed plan |

### Existing systems

| System | How it works | Human final call |
|---|---|---|
| [TradingAgents](https://github.com/TauricResearch/TradingAgents) | Bull and bear alternate, one round by default, then a manager agent. No citation check in the prompt | Not described |
| [Bull-v-s-Bear-AI](https://github.com/Karthikeya0008/Bull-v-s-Bear-AI) | Fixed rounds, code strikes unsupported claims, free tiers | No |
| [AutoGen pattern](https://microsoft.github.io/autogen/dev/user-guide/core-user-guide/design-patterns/multi-agent-debate.html) | 4 solvers, 3 rounds, majority vote | No |
| [Suprmind](https://suprmind.ai/hub/insights/ai-for-competitive-analysis-a-validation-first-playbook/) | Models argue competitive claims labelled confirmed, contested or unverified. Closest product found | Not described |
| [MockTrialOnline](https://dev.to/jesperdeng/i-built-an-ai-mock-trial-platform-because-practicing-law-shouldnt-require-a-full-cast-2cl5) | Human attorney against AI counsel, AI judge | AI judges |

Nothing found combines a labelled competitor table with a debate a human judges. The search was limited, so this does not prove none exists.

### What this means

- Debate may not beat a single AI critic, so compare the two on our own test cases.
- We cannot claim better decisions, because no answer key exists for them. Measure planted traps found and labels misused.
- Check citations in code. The strongest results depend on verified evidence.
- Keep rounds short and fixed. Extra rounds and judge questions showed little gain.
- Do not force disagreement when evidence is one-sided. Report only the attacks the evidence supports, and say when they are weak. This is our inference, untested by any study found.
- Do not let a weak attack read as a passed test. Let an AI change position only when a claim is cited.

## Access errors

[Siteline](https://siteline.ai/blog/ai-agent-software-benchmark/), a vendor benchmark, ran one model on one task across 100 B2B products (N = 534).

- 30% of runs had at least one error.
- 25% of errors were "URL not accessible" or "URL not allowed". The page also words this differently, so the basis is unclear.
- 13% of runs mentioned JavaScript problems. These were not counted as errors.
- Runs with access errors took 58% of content from third parties, against 12% for runs without errors.

Fixes in order:

1. Official pages and APIs, with sitemap or search-based URL discovery.
2. Local browser rendering for JavaScript pages. If a bot check still blocks the page, retry once through a scraping API (`docs/adr/0004-scraping-api-for-bot-blocked-pages.md`). The hackathon rules do not mention site terms or robots.txt (checked 2026-11-16); we declare the scraping API anyway.
3. Saving each fetched page with its date and a hash. This also feeds the golden set.
4. Wayback Machine archived copies, labelled with their date.

If a site blocks agents, retry through a scraping API; if it still fails or needs a login, label the claim unknown and record the reason (changed 2026-11-16, see `docs/adr/0004-scraping-api-for-bot-blocked-pages.md`).

Notes from 2026-11-16, unverified:

- No study was found of how often pricing pages block agents. The team should try about 20 competitor pricing pages from a laptop and count blocks.
- A [vendor test](https://www.scrapingbee.com/blog/bots-blocking-bots-in-llm-driven-browsers/) found cloud-server runs stopped at a Cloudflare challenge, while a home connection passed. A deployed demo runs on a cloud server, so it may be blocked more than a laptop.
- [Cloudflare signed agents](https://blog.cloudflare.com/signed-agents/) lets approved agents identify themselves. The first members are large operators such as ChatGPT agent, so it is not open to us.
- ScrapingBee offers only a 1,000-credit trial (stealth requests cost about 75 credits each, so about 13 runs of one page). It gets past bot checks by sending requests through home and mobile IP addresses and a real browser, so the request looks like a person at home. It may break site terms. Replaced by Scrapfly on 2026-11-22, whose free tier renews monthly (see ADR 0004). The Equal Access runtime policy covers models only; the AI Disclosure still lists it as a tool.
- Bot checks work in layers: the IP address (cloud servers look suspicious), the request fingerprint (headers and how the connection is set up), whether the page's JavaScript runs, and behaviour such as speed. A plain Python request fails the second and third layers on protected sites; a local browser such as Playwright passes more. Unprotected pages work with either. A login wall is not a bot check: no tool gets past it without an account.

## Free tools

Limits were reported by a research subagent and not rechecked. Confirm them before use.

| Tool | Reported free limit |
|---|---|
| Firecrawl | 1,000 credits/month |
| Tavily | 1,000 credits/month |
| Serper | 2,500 queries on signup |
| Exa | $10 credit, reset terms unclear |
| Jina Reader | 20 requests/minute without a key; check the licence |
| Crawl4AI, Playwright | Open source, run locally |

## Inputs for metrics and golden set

- Score per claim, and report each label separately instead of one accuracy number.
- Count made-up prices and wrongly labelled unknowns.
- Record each source's access state: readable, JavaScript only, blocked, contact sales or unreachable.
- Save pages with date and hash, then plant traps for the four failures.
- Papers use two labellers. We will use one team member, and state this limit.
- Compare code-only checks with an LLM evaluator agent, and test 1-4 search rounds.

## Time saved estimates

Read on 2026-11-15 by research subagents from arXiv PDFs. Key quotes for Si, Spatharioti, Fan, Liu and GDPval were rechecked in the PDF text. No study times competitor or pricing research by hand, so every row is a proxy.

### Per-step times

| Step | Time | Source | Setting |
|---|---|---|---|
| Find and compare one fact across two products | 3.4 min by search, 1.6 min with LLM search | [Spatharioti 2023](https://arxiv.org/abs/2307.03744) | 90 MTurk workers, car specs. Closest task to ours |
| Find one simple fact with Google | 3.37 min | [Xu 2023](https://arxiv.org/abs/2307.01135) | 95 Prolific participants |
| Check one claim on the open web | 8.8 min | [Fan 2020](https://arxiv.org/abs/2011.05448) | MTurk, political claims |
| Check one claim with Google, three claims per task | about 3.9 min (11.78 per task) | [Xu 2023](https://arxiv.org/abs/2307.01135) | Same study as above |
| Check one claim against passages already retrieved | 2.53 min | [Si 2024](https://arxiv.org/abs/2310.12558) | 80 crowdworkers, Wikipedia claims |
| Check the citations in one AI search answer | about 4 min | [Liu 2023](https://arxiv.org/abs/2304.09848) | 34 trained annotators |
| Check support when the citation points to the exact passage | about half the time of whole-document citations | [Slobodkin 2024](https://arxiv.org/abs/2403.17104) | MTurk |
| Expert review of an AI deliverable | 109 min against 404 min by hand | [GDPval 2025](https://arxiv.org/abs/2510.04374) | 220 expert tasks |

### Why review time must count

- AI made experienced developers 19% slower, while they believed it made them 20% faster ([METR 2025](https://arxiv.org/abs/2507.09089)).
- Only 9.77% of cited answers were checked, and random citations still raised trust ([Ding 2025](https://arxiv.org/abs/2501.01303)).
- When the AI was wrong, people checking its explanation scored below no evidence at all ([Si 2024](https://arxiv.org/abs/2310.12558)).

### Estimate (inference, unverified)

Time saved = 1 - (agent run time + review time + redo time) / manual time, following GDPval.

- Task: 4 competitors, 5 claims each, so 20 claims.
- By hand: finding about 40 min (12 lookups at 3.4 min, Spatharioti) plus checking 78-176 min (20 claims at 3.9-8.8 min, Xu and Fan), so roughly 2-3.5 hours. About 70 min at the low end if finding and checking happen in one pass.
- With the agent: review 20-50 min with page links (Si), or about half that, 10-25 min, with exact-passage links (Slobodkin), plus run time.
- Decided 2026-11-17: the manual side stays this estimate from published studies, cited and marked as an estimate. The rules accept a "measured or reasonably estimated" saving. The agent side is our own measurement.
- Count the review time the founder should spend, not what people actually spend.
- Report a range, never one number above 80%. Add a line for when the agent is often wrong.

### What this means

- Link each claim to the exact quote on the page, not just the page. It is the strongest lever on review time found.
- Review cards cover only conflicting claims. There is no spot-check step; every citation opens the exact quote instead (see "Evidence still needed" in `docs/problem-statement.md`).

