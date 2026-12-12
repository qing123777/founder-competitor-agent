# Design Notes

Ideas to revisit after the metrics are set. Sections marked decided are settled; the rest are candidates.

## Evaluator agent (decided 2026-11-21: one component)

The checker and the evaluator agent are one component, the evaluator agent (decided 2026-11-21). It is a Hermes subagent with its own LLM and its own context window, so it does not inherit the main agent's reasoning and should be less prone to confirmation bias (the team's assumption, partly supported by the research under Models below; decided 2026-11-21). It can search on its own.

Loop limit (decided 2026-11-21, so the agents never pass a claim back and forth forever): when the evaluator agent finds evidence against a claim, it sends that evidence to the main agent. The main agent reads that source once, and then the loop stops for that claim. The limit is enforced in Python code, not by telling the agents in a prompt, because an agent may not follow an instruction (decided 2026-11-21). Our code counts send-backs per claim (`RunBudget.send_back`, max 1; decision 4 below): after a claim is sent back once, further disagreeing pages for it are refused. A new claim, such as one from a new question by the founder, gets its own counter. Then code sets the label.

Run limits, also in code (decided 2026-11-21, numbers untested): at most 10 minutes and 100 tool calls per run. When either is reached, the agent returns what it has, and each unfinished claim is unknown with the reason "Time limit reached" or "Tool call limit reached". Record run time and tool calls per run; until measured, the numbers are a known limit.

Models: in the first version both agents use the same model. Then compare on the golden set: same model for both, against two open-weight models from different families (decided 2026-11-21). Evidence so far, unverified preprints: [LLMs as a Jury](https://arxiv.org/html/2607.10139) reports that independently trained models make errors that are less correlated (error correlation 0.47 across families, 0.52 within one family, 0.68 when resampling one model). Its setup is voting, not cross-checking, so it only partly fits ours.

Delegation: at implementation, try the async (non-blocking) version of Hermes delegation, and test in a sandbox that two tasks really run at the same time (decided 2026-11-21).

Sandbox result (2026-11-21, Hermes commit `a3b993b`, real `AIAgent` and `delegate_task`, scripted fake model, no API key): it works. Two child tasks of 5 seconds each overlapped and took 5.02 seconds in total, and the parent made another tool call and finished its turn before they ended. Facts from the code, which correct the third-party write-ups:
- There is only one tool, `delegate_task` (actions `spawn`, `list`, `steer`, `stop`, `continue`). There is no `delegate_task_async` or `check_task`, and `background=true` is deprecated and ignored. Top-level delegation always runs in the background.
- Results are pushed back to the parent as a new turn after the children finish; the parent cannot poll or collect them mid-turn.
- It falls back to blocking in a one-shot CLI run, cron, a stateless HTTP server, or when the pool is full (`delegation.max_concurrent_children`, default 10). This matters at three stages: when designing how the web app calls Hermes (a long-running process, not one per request), in tests (run them in the same mode as the deployed app, or they may pass while blocking), and at deploy. When development reaches the web app or deploy, raise this first and ask the user any open questions (decided 2026-11-21).
- Children cannot use `clarify` or delegate further, so every question to the founder comes from the main agent.
- ~~The per-claim counter must also count `steer` and `continue`~~ Dropped 2026-11-23: our code spawns evaluator agents and the models never see `delegate_task`, so nothing steers or continues. Code counts send-backs per claim instead (see As built in ticket #6).
- Install needs Python 3.14 and `uv sync --frozen`; a plain install failed on a pinned-version clash.

As built in ticket #4 (2026-11-22, not yet reviewed by the user):
- Code, not the main agent's model, hands each claim to the evaluator agent: the `record_claim` tool stores the claim unchecked and calls `delegate_task` itself with `background=True`, one subagent per claim. So no claim can skip the evaluator agent. The evaluator agent calls the `check_support` tool, which runs the support check in code and stores the label. A claim no evaluator agent checked ends unknown with the reason "The evaluator agent did not check the claim".
- Inside the app's long-running process (Hermes embedded, no gateway) delegation is non-blocking: a test makes the support check wait until the main agent has ended its turn, and fails if delegation blocks. The run waits for the evaluator agents with `has_live_for_session`, up to 300 seconds (untested number; ticket #8 owns limits). Completion events stay in Hermes' in-memory queue, which nothing reads; harmless at demo scale. Since ticket #8 that wait ends at the run's time limit instead.
- Children inherit the parent's toolsets in Hermes; since #37 code gives every evaluator agent the `evaluator` toolset only (`check_support`, `relay_question`) and the main agent and page readers do not get it, so no request carries tools its agent never calls. `check_support` still refuses calls from a main agent's session. The models never see `delegate_task` (their toolsets are `pricing`, `claims` and, since #11, `knowledge`), so only code spawns, and nothing steers or continues an evaluator agent.
- More than `delegation.max_concurrent_children` (default 10) claims at once makes the next spawn fall back to blocking; it still works, only slower.
- The NLI provider is any HTTP endpoint in the Hugging Face text-classification format (`NLI_URL`, optional `NLI_API_KEY`), meant for a self-hosted `cross-encoder/nli-deberta-v3-small` (Apache-2.0; declared in `docs/ai-disclosure.md`). Where the real model runs is still open (superseded 2026-12-08: it runs as its own Render service, `pricing-nli`; see `docs/deploy.md`). Without `NLI_URL`, no claim can be verified. The support check also compares every number in the claim with the quote in code, and the hypothesis sent to the model states only the value ("It costs $49 per seat / month."), since the quote rarely names the company or plan.

As built in ticket #8 (2026-11-22, not yet reviewed by the user):
- `src/pricing_agent/limits.py` holds the limits (`RunLimits`: 600 s, 100 tool calls, 3 search rounds per claim) and one `RunBudget` per run. Tests pass smaller limits through `Settings.run_limits`.
- Tool calls are counted in our own tool handlers (`record_claim`, `check_support`, `search_knowledge_base`), across the main agent and every evaluator agent, because Hermes' iteration budget is per agent. Any tool added later must call `budget.use_tool_call()` too. An evaluator agent's call is counted against the run that owns its claim id; a call with an unknown claim id is refused without being counted (bounded by Hermes' own per-agent budget). Each `delegate_task` spawn of an evaluator agent counts as one tool call too, (only spawns happen; see ticket #6 for the send-back count). A refused spawn leaves its claim unchecked, so it ends unknown with the limit reason. So a claim costs 3 calls: `record_claim`, the spawn, `check_support`.
- Since 2026-12-13 each concurrently searched competitor gets a fixed share of the tool calls left
  (`RunBudget.split`): shares add up to the remaining run budget and differ by at most one call. Unused calls
  are not reassigned because the other workers have already started. When a share is used up only that
  competitor stops; when the shared run calls run out, every worker stops with "Tool call limit reached". A
  2026-12-04 run that motivated the guard spent 75 of 100 calls on its first competitor's 25 claims. The
  equal split is untested against other splits (evaluation planned).
- `search_knowledge_base` is counted against the main agent's run. An evaluator agent's session cannot be traced to its run (Hermes does not tell us its session id), so its calls are refused without being counted; its task never needs the knowledge base.
- At a limit, code refuses further tool calls, interrupts the main agent and its evaluator agents, and the run returns what it has. The main agent runs on its own thread, so the run ends at the deadline even if an interrupt does not stop it. Unfinished claims (every claim of the run still without a label, a check cut off mid-way included) become unknown with "Time limit reached" or "Tool call limit reached" (the reason names the limit that was hit, so the founder knows which one). A check or claim that lands after that cannot change the result. When a run stops at a limit, a claim whose evaluator agent had already ended without checking it also gets the limit reason, since Hermes does not report per claim which evaluator ended. The fetch before the agents is not cut off by the deadline yet; real fetching (#9) has its own per-request timeouts, not tied to the run's deadline. If no claim was recorded yet, the run adds one unknown price claim with that reason.
- The deadline counts from the start of the run, Hermes' one-off import (about 8-20 s on the first run in a process) included.
- Search rounds: reading the competitor's page is each claim's first round, stored in `claims.rounds_used`. Since #6 a send-back reads another page for a claim, which uses a round (`RunBudget.use_round`); at the 3-round cap the claim ends unknown with "Search round cap reached".
- Run records live on `runs`: `run_seconds`, `tool_calls`, `direction_questions` (counted since #12) and `limit_reached`, returned as `records` by `GET /api/runs/{id}`. Provider switches are stored per run since #9 (`provider_switches` table, returned as `provider_switches`): the main agent's LLM switches, search and fetch switches, and since the batch review also each follow-up's LLM switches. An evaluator agent's LLM switches are not stored: Hermes builds it without our status callback, so only Hermes' own `Fallback activated` log line (INFO) notes them.

As built in ticket #5 (2026-11-23, not yet reviewed by the user):
- Labels are set in code (`labels.py`), in two steps. When the evaluator agent's `check_support` runs, a claim that passes the support check gets a label from its own source: an official page gives verified for a price or what a plan includes, and company-claimed for a `basic` claim (such as "#1 AI support agent"); a third-party page gives unknown "Third-party only: …"; an archived copy gives unknown "Only an archived copy: …". When every claim is checked, `settle` compares claims about the same fact (same company, kind and plan, "Pro plan" being "Pro"; billing too, but a claim with no billing joins its plan's only billing; an included amount's unit too. "$" and "USD" are one currency) and applies the fallback table: newer official page verified and the older outdated, linked to it (`replaced_by` in the API, `replaced_by_id` in the table; `replaces_id` stays unused); same dates, or an undated page that differs, give conflicting with both values in the reason; an archived copy is outdated when it differs and a note when it agrees; an official value turns a third-party figure into a note ("Third-party figure (…); the official page says …"); third-party only lists every figure. Only claims with an amount take part, so plan features in text never conflict.
- More sources: the main agent has a `read_page` tool (one tool call each) to open another page. Since #37 a page reader reads it (a short conversation of its own that sees only that page) and records its claims with that page as `source_url`; the main agent gets back what was recorded, never the page text, so its conversation does not grow by a page with each read. Code sets the source type: the competitor's own site is official, a Wayback copy of it an archived copy, anything else third-party. A claim from a page the run has not read is refused. Since #6 and #11 the main agent can also find these pages through web search.
- Page dates come from the page's markup only (`htmldate`, no text search: a test found it took a footer's copyright year as the page date). A page with no date in its markup has no date.
- When the competitor's page cannot be read (blocked, login, unreachable; not when its robots.txt says no), code asks the Wayback Machine for the newest copy and the main agent reads that; its claims stay unknown with the page's reason and the old value and date.
- Contact sales: a price whose quote sends visitors to sales and has no number is unknown "Contact sales: the page shows no price", never reaches the NLI model, and any number the model gave is dropped. A page with contact-sales wording and no amount gets the access state "contact sales". A page whose text has no amount but whose images look like prices gives unknown "Price shown only as an image"; a value the model gives for it is replaced by "Unknown". In both cases code adds the unknown price when the model records none. Since the 2026-12-02 real run: a page whose HTML holds no text at all (drawn by JavaScript, which we never run) gets the access state "javascript only", is not saved and is never shown to a model; the run then tries its archived copy as for any page it cannot read, else the price is unknown "The page shows no text without JavaScript, so its prices could not be read". A competitor whose pages give no claim at all gets the unknown price "No price was recorded from the page", so a confirmed competitor never drops out of the results. A claim that repeats one already taken from the same page (same plan, kind, billing and inclusion, and the same amount in the same unit, or for no amount the same words; a unit only one of them names does not tell them apart) is refused with "Already recorded as claim N"; a claim whose check failed does not count, so it can be recorded again correctly.
- Amount and currency are read by code from the value as shown (`price-parser`), so a model that converts a currency changes nothing.
- UI: an outdated claim shows "Replaced by [n]", which opens that citation, and sorts after the current value; the side panel shows the page date.

As built in ticket #6 (2026-11-23, not yet reviewed by the user):
- Decision 4 (2026-11-23): the send-back limit is counted per claim in our code (`RunBudget.send_back`, max 1), not by counting `delegate_task` `spawn`/`steer`/`continue`. The steer/continue acceptance line was dropped from spec #1 and ticket #6.
- Code runs the cross-check, not a model (`crosscheck.py`, called from `_search_and_check` in `runs.py` once the main agent and its evaluator agents have finished). Rules (`cross_check_need`): none for a claim that is not supported, a `basic` (company-claimed) claim, or a supported official page (every page is read in this run, so it counts as fresh); another source for a conflicting claim (labels compared as `settle` would) and for an archived copy (the official page would not open); for third-party only, another source when its date is recent and a newer source when its date is missing or older than 365 days (untested number, `OLD_AFTER`; tune on the golden set, #15). Without a search provider nothing is cross-checked.
- The search: one query `"<company> <plan> pricing"` through the search chain (a tool call of the run). Each candidate page read, at most the search's hits, is one search round of the claim (`RunBudget.use_round`, cap 3, round 1 is the page the claim came from) and one tool call; an already saved page costs no fetch but still a round. A claim that needed more rounds than its cap stays unknown and its reason starts "Search round cap reached; ..." (only when its label is unknown).
- What a candidate page says (`evidence_from`, in code): a sentence naming the claim's plan that states the claim's amount supports it (stop looking); only other amounts is evidence against. For the newer-source rule the page needs a date later than the claim's page (or the claim's page has none). Only claims with an amount and a plan can be compared. A price is compared only with sentences that show money, and a sentence that prices the other billing period (annual against monthly) is skipped. Currencies are not compared yet, so a different currency still looks like a disagreement; the golden set should show how often. A claim with no amount or plan (such as a feature in text) is never cross-checked.
- Evidence against sends the claim back once (`progress.sent_back`, the caption names the host and the sentence). The main agent then runs on that page (a new session, `run-<id>-<part>`) with a task naming the one fact to record; its claims go through the same evaluator agents, and `settle` compares them with the claim (an official page's figure turns a third-party figure into a note, and so on). Further disagreeing pages for the same claim are refused by code and never recorded. Claims recorded during a send-back are not cross-checked again, so the loop ends.
- The side panel shows "Search rounds used: N" in the evaluator agent section (a plain line; the redesign owns the styling). A search or page read that the run limits refuse ends the cross-check there: the claim keeps its label.

As built in ticket #12 (2026-11-23, not yet reviewed by the user):
- The main agent has an `ask_founder` tool (question, 2-4 options, and its own `default_option`, never shown); an evaluator agent has `relay_question` (same form plus `claim_id`), which code shows to the founder with its wording unchanged (code relays it, so it costs no extra LLM call; "through the main agent" in the spec means the main agent's run, not a second model call) and which returns the answer to the evaluator agent. Both go through our own API (ADR 0005), not Hermes' `clarify`: `GET /api/runs/{id}` shows `pending_question` (id, question, options, `asked_by`) while an agent waits, and `POST /api/runs/{id}/questions/{qid}/answer` takes `{answer, other}` (an option as written, or typed text with `other` true; 422 otherwise, 409 when already answered or no longer waited on, 404 for another visitor's run).
- Options: 2 to 4 different ones, else the agent is told to try again; a trailing "(Recommended)" is cut from any option (decided 2026-11-23), nothing else is reworded. "Other" is always offered by the UI, not listed in `options`.
- At most 3 per run (`RunLimits.max_direction_questions`), counted from `direction_questions` rows, so the competitor confirmation (written when the proposal is shown) is the first. Code answers a 4th `ask_founder` with an error telling the agent to decide itself; nothing is stored or shown. A run started on a named page has no confirmation, so it may ask 3.
- `changed_search` is true when the founder typed an answer (Other) or picked an option other than the agent's `default_option`; it is false when the founder picks the default, and false when nobody answers. An agent that gives no default gets true for every answer (untested definition; check on the golden set whether it tells anything).
- Waiting: the run's clock stops while a question waits (`RunBudget.begin_wait`/`end_wait`), like the time to confirm the competitors. A question nobody answers for `max_question_wait_seconds` (300, untested) ends without an answer, `answered_at` set, `answer` empty, `changed_search` false, and the agent is told to decide itself. A run that reaches a limit while waiting also ends the wait. The tool call itself counts as one tool call of the run.
- Later agents learn the answers: each next competitor's main agent starts with "The founder's answers to your direction questions so far". An answer does not change the claims already recorded.
- UI: `DirectionQuestion.tsx` sits below the progress view while a question waits (the user picked below over above on 2026-11-26, prototype on branch `prototype-12-card`). It is a white panel with a cobalt outline and left rule, a pulsing cobalt dot and "The search waits for your answer"; options are outline buttons, "Other" is cobalt text. Not a solid cobalt panel: that look belongs to the checkpoint. The page looks for a question every second while the run goes on (no progress event carries it, since events belong to a claim); kept on 2026-11-26. Follow-up: push the question over the SSE progress stream instead of polling.

As built in ticket #13 (2026-11-23, not yet reviewed by the user):
- Progress events live in `progress_events` (`progress.py`), written in the same transaction as the claim change they describe: found when `record_claim` stores a claim, handed just before the evaluator agent is spawned, checking when `check_support` starts, labelled when a label is stored (by the check, at the run's close for unchecked claims, for a price code adds, and when `settle` changes a label or reason). Sent back (`progress.sent_back`) is emitted by the cross-check (ticket #6).
- `GET /api/runs/{id}/progress` streams them over SSE (`sse-starlette`, keepalive ping every 15 s, `X-Accel-Buffering: no`). It polls Postgres every 0.3 s, replays everything on a new connection (a reload), resumes after `Last-Event-ID`, and ends with an `end` event carrying the run status. The browser uses native EventSource (`useRunProgress`).
- The run's id is in the address (`#/runs/<id>`), so a reload during a run shows it again. The evidence matrix shows labelled claims while the run goes on: the page fetches the run again after each labelled event and when the stream ends (it no longer polls every second).
- `RunProgress.tsx` started plain; the UI redesign (`b381dd6`) added the two line-drawn agents (`DESIGN.md`, screen 3).
- With ticket #11 (merged 2026-11-23): events fire for every confirmed competitor's claims, including the unknown price of a competitor reached after a limit. The stream stays open while a run is `proposing` or `running` and ends with the status otherwise; the page opens it only once the founder has confirmed the competitors, and polls the run while it proposes. The proposal phase has no progress events: each event belongs to a claim (`claim_id` is required), and proposing makes none. Left open: show the main agent's knowledge base and web searches while it proposes.

It checks every claim, not only conflicting ones. After the main agent finds a claim, the evaluator agent does two jobs:

1. **Support check**: code confirms the quote is really on the page. Then an NLI model (natural language inference: does this quote support this claim?) checks the meaning, so the same fact in different words still counts. Open-weight, from Hugging Face; the code is built for `cross-encoder/nli-deberta-v3-small` (see As built in ticket #4).
2. **Cross-check**: fixed rules, not a model, decide when to look for another source.

| Claim | Cross-check |
|---|---|
| From the official pricing page, the quote supports it, and the page is dated or was read this run | None |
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

To read before choosing: [To Jev or Not to Jev: When Can System-1 Decision Models Replace LLM Judges?](https://arxiv.org/pdf/2611.00505) and the [perturbation audit](https://arxiv.org/pdf/2611.12521). Compare against the NLI model on the golden set before adding it. Decided 2026-11-29: not in the first version; try it only if the NLI model scores poorly on the golden set (#15).

## Search

Choosing competitors (decided 2026-11-21): the founder describes their product. The main agent proposes up to 3 competitors (was 5 until 2026-11-29) from the knowledge base and from search. The founder confirms or edits the list before any price search. This counts as one direction question.

Search rounds (decided 2026-11-21): the main agent decides when it has enough, but code caps it at 3 rounds per claim. Then the claim is unknown. This cap is separate from the one extra search after the evaluator agent sends a claim back. The 3 is untested: compare 1-4 rounds on the golden set.

Search API: the deployed demo uses the team's own free-tier key, kept on the server, so judges need no key. Provider: see Runtime services below.

## Knowledge base

A teammate's idea, added 2026-11-17. A shared store of basics on AI agent companies, used by the main agent and the evaluator agent, so search goes after deeper, specific facts. Its facts still need a source and a date, like any claim.

Decided 2026-11-21:
- Its facts can enter the evidence matrix as claims, with source and date (decided 2026-11-21).
- Basic facts only: what each company does, its website, pricing page and About page URLs, and pricing unit. Prices are not stored; search reads them live each run.
- Fixed: the agents only read it during a run.
- Its facts come only from pricing pages and About pages, so it follows the saved-pages rule (2026-11-21).
- Postgres, no vectors in the first version. The data is short rows, so no chunking or embedding. Add pgvector and an open-weight embedding model only if long text goes in later.
- Start from existing datasets (candidates, unverified: [DeepNLP AI-Agent-Marketplace-Index](https://huggingface.co/datasets/DeepNLP/AI-Agent-Marketplace-Index/tree/main), [Meo-Advisors ai-platforms-catalog](https://huggingface.co/datasets/Meo-Advisors/ai-platforms-catalog), [Gravity CSVs](https://gravity.fast/data/ai-agent-pricing-changes/)). No found dataset lists AI agent companies with their pricing pages.

- Hosting: a free hosted Postgres first (Neon is the pick, see Runtime services; Supabase pauses when idle), with a seed file in the repo to rebuild it. If that fails, judges run it locally with Docker.
- Before seeding, run the evaluator agent once over every row from the datasets, against each company's pricing or About page, and keep the date. The team still checks each dataset's licence.

As built in #31 (2026-12-04):
- Search reads the text word by word: a company matches when its name, a text fact or a tag holds any of the words (any case). Web-address facts (website, pricing page, About page) are left out, since every company has them.
- Common words (such as "ai", "agent", "saas", "the") and words under 3 letters are dropped, unless they are all the search has. Both the word list and the 3-letter cutoff are untested tuning.
- A plural is trimmed to its singular ("calls" finds "call", "agencies" finds "agency"). At most 10 words are used.
- Companies matching more words come first. The agents' tool gets the best 8 only, to save tokens; the company directory shows every match.
- When the proposal ties on shared tags, a company that does only what the product does comes before one that also does other things.
- The seed grew from 12 to 25 companies, adding 13 AI customer-support, helpdesk and contact-center companies, so a customer-support founder's search finds support companies. Some quotes support their tag only weakly (Cresta "customer: enterprise", Voiceflow "agent platform"): a person checks them later.

Constraint on the whole stack: once deployed, judges must reach it easily and for free, within the rules (no paid AI models).

Not decided: a market-overview layer (common pricing units, company categories).

Decided 2026-11-22:
- The founder can browse and search the knowledge base on its own page, as a directory of AI agent companies. Same data the agents read; no second store.
- Each company also gets a few tags: what it does, its customer type and its pricing unit. Before the run, the founder describes their product; the main agent ranks companies by how many tags overlap and proposes the closest as competitors. The UI shows this as an overlap map the founder picks from (to try; it needs a clear product description). Tags live in Postgres; no graph database.

Built in #10 (2026-11-22):
- Datasets and licences, checked 2026-11-22 on each Hugging Face dataset card (`license: mit`): [DeepNLP/AI-Agent-Marketplace-Index](https://huggingface.co/datasets/DeepNLP/AI-Agent-Marketplace-Index) (MIT, revision `1841a45c`) and [DeepNLP/ai-agent-directory](https://huggingface.co/datasets/DeepNLP/ai-agent-directory) (MIT, revision `7d4b772b`). They are recorded in the seed file too. Only the company name and website are used, to pick candidates. Neither has a price field. Many index rows are articles or blog posts, not vendors, so candidates are picked by hand. The ai-agent-directory rows are directories and large platforms, so none are used yet. Avoided: `Meo-Advisors/ai-platforms-catalog` (CC-BY-NC), `e2b-dev/awesome-ai-agents` ("Other" licence).
- Pipeline: `scripts/knowledge_drafts.py` holds the drafted rows, with each fact tied to an official pricing or About page plus a quote. `scripts/build_knowledge_seed.py` reads each page and runs the checks in `pricing_agent.knowledge_seed`. It writes only passing facts to `data/knowledge_base/seed.json`, dated with the read day. The app rebuilds the knowledge base from that file at every start.
- Checks today are code only: known field, no price, and the quote is on the saved page (or the URL is on the site that was read). The evaluator agent's support check (#4, now built) plugs in as one more `Check` once an NLI endpoint runs. Until then, whether the quote supports the drafted value was judged by the agent that drafted it. Each fact's `checked_by` says which checks it passed. (Superseded 2026-12-08: an NLI endpoint now runs, the `pricing-nli` Render service.)
- Read-only for agents: they reach the knowledge base only through the `search_knowledge_base` tool. Its connection is a read-only Postgres transaction, so a write fails.
- Claims still store `company` text. Since #11 a claim of a confirmed knowledge base competitor also stores its `company_id`.

## Features included in each plan (decided 2026-11-22)

What each plan includes, such as limits, seats and key features, is a claim and is checked like a price, because it shapes what the price buys. It appears in the evidence matrix next to the price. A general feature-by-feature product review is not built.

As built in ticket #7 (2026-11-23, not yet reviewed by the user):
- An `included` claim has an `inclusion` (`claims.inclusion`): `usage` (included in a paid plan), `free quota`, `seats` or `feature`. The main agent names it in `record_claim`; code (`includes.py`) reads the amount from the value as shown (`price-parser`, as for prices) and keeps the model's unit, else the word after the number ("conversations"), else `seat` for a seat limit. A number with a scale letter ("10k", "1.5M") keeps no amount, since `price-parser` would read 10: no amount beats a wrong one. A value with no number is a feature whatever the model called it ("Unlimited seats" too), and a feature keeps no amount, currency or unit: one line of text. A feature whose text holds a number ("24/7 support") stays a feature when the model calls it one; called usage, it is stored with amount 24.
- At most 2 features per plan of one competitor ("Pro plan" is "Pro"; 5 until #30, which found 28 claims for one company on a real run): code refuses the third `record_claim` with a message to the main agent; the refused call still counts as a tool call. A feature whose check already failed takes no place; one still being checked does, so a made-up feature checked late can still keep out a later one. The main agent picks the 2 by overlap: its first message now starts with the founder's description and, when proposed (#11), the product's tags. Nothing in code ranks the features by overlap; the model chooses, code only caps.
- Checks, labels and progress are the price's: the evaluator agent's support check (quote on the page, the code number check, NLI with "It includes …"), `label_claim` and `settle` (numbers only; features have no amount, so they never conflict; `settle` compares an inclusion only with the same inclusion and unit of the same plan). Progress captions: "Found what Pro includes: …", "Found the free quota of Free: …", "Found a key feature of Pro: …".
- Matrix rows: Plan price, Included usage (usage and seat limits), Free quota, Key features, Company facts. Each value shows its plan in front ("Pro: …"). An `included` claim from before #7 (no inclusion) shows under Included usage. `@tanstack/react-table`, listed for #7 in `docs/ticket-tools-research.md`, is not used: the existing table was enough, and the UI redesign will restyle it.

## Claim table (draft 2026-11-22)

Draft fields, with an example matrix: https://claude.ai/artifact/Y5qM7agTqaeksQoxAAGp2C. Fields: `id`, `run_id`, `company_id`, `plan`, `kind` (price, included, basic), `value_text`, `amount`, `currency`, `unit`, `billing`, `quote`, `source_id`, `label`, `reason`, `nli_score`, `rounds_used`, `replaces_id`, `founder_pick`. The founder sees only the evidence matrix and the citation side panel, not the table.

Decided 2026-11-22:
- One fact per claim: a price and what the plan includes are separate claims.
- What a plan includes is stored two ways: numbers (free quota, usage included in a paid plan, seat limits) as amount and unit, usable in the comparable bill; features without a number as one line of text, at most 5 per plan, picked for their overlap with the founder's product. (Superseded: unit prices replaced the comparable bill on 2026-11-29, and #30 cut key features to at most 2 per plan; see "Inclusion" in `GLOSSARY.md`.)
- Currency is kept as shown in the evidence matrix. ~~No exchange-rate conversion~~ (decided 2026-11-22, reversed 2026-11-29 in spec #21, ticket #26): unit prices and ranges can be shown in a currency the founder picks, converted at the day's reference rate from Frankfurter (ECB), shown with the rate and its date. The rate is fetched once per run and stored with it; a currency with no rate stays as shown, with a note. Unit prices open in USD (decided 2026-11-29); when the rates cannot be fetched they stay as shown, with a red warning under the dropdown. One symbol map (`currency.SYMBOLS`, read by `currency.code_of`) serves the conversion, the label rules and the no-price check. A follow-up takes the same currency as the review (#38): the model sees the converted unit prices, and the price check accepts a converted figure, also rounded to 2 to 6 significant digits, only when the reply names it in that currency.
- A claim belongs to one run. Each run searches again, since prices change often; older claims are kept as a record, so the founder can see a change (and Module 4 can compare weeks).

## App shape (decided 2026-11-22)

- A Python backend with Hermes, and a React frontend (the open-source UI candidates are React), shipped as one Docker container. The tracer-bullet ticket proves Hermes runs in this shape.
- All state lives in Postgres, nothing only in memory: free hosts without a card sleep when idle (Render, Koyeb, SnapDeploy per 2026 comparisons, sources conflict; Oracle Cloud stays on but usually needs a card; Fly.io has no free tier). After waking, runs and answers are still there. Recheck hosts at the deploy ticket.
- No login. Visitors are told apart by a browser session; each sees only their own runs, and runs per visitor are limited so free quotas last through judging.
- UI text, prompts and agent answers are in English.

## Open-source components (decided 2026-11-22)

Use open-source UI and agent libraries where they fit the direction (superseded: the app uses shadcn/ui, see `PRODUCT.md` and `DESIGN.md`). Each one used goes in the AI Disclosure.

## Evaluator agent in parallel

The evaluator agent checks claims while search keeps going, instead of after it ends. Try it at implementation with Hermes async delegation (see Delegation above; the sandbox showed tasks overlap). Keep it if the measured run time drops and golden-set scores do not.

As built in ticket #28 (2026-11-29, not yet reviewed by the user): the first real run spawned an evaluator agent per claim at once and hit OpenRouter's free limit (20 requests a minute), so claims went unchecked. Now `llm_pace.py` paces every model request of the process: one sliding window per provider address, 20 requests a minute by default (`LLM_REQUESTS_PER_MINUTE`). A 429 that still comes back is waited out when the provider says how long (Retry-After, else X-RateLimit-Reset) and sent again, up to 5 times and 2 minutes per request; a 429 that says nothing, or a longer cooldown such as a used-up daily quota, goes to Hermes, which retries 3 times and moves to the next provider. Unverified: whether OpenRouter's per-minute 429 carries one of those headers. At most 3 evaluator agents run at once across all runs (`MAX_EVALUATORS`); the main agent's `record_claim` waits for a free place (so while all places are taken the main agent does not search on), and a run that hits its limit while waiting leaves the claim unknown with that reason. The paced client ignores proxy settings, which Hermes' own builder honoured. How: `_ensure_hermes` rebinds Hermes' HTTP client builder (`agent.process_bootstrap.build_keepalive_http_client`) to a paced one, as it already does for `_PARALLEL_SAFE_TOOLS`, and raises Hermes' own background-delegation cap (10, which refused the rest) to 100 so ours is the one that counts. Recheck both when Hermes is updated. The defaults are not measured. Unverified estimate: a page with 28 claims needs about 85 model requests (two per evaluator agent plus the main agent's turns), so over 4 minutes at 20 a minute, close to half the run's 10-minute limit.

Confirmed competitors also run in parallel (2026-12-13). Their pricing-page searches are independent, so
`runs.py` starts up to three bounded workers (`MAX_COMPETITOR_WORKERS`, default 3) instead of finishing one
competitor before opening the next. The remaining run tool calls are split into fixed, near-equal shares
before the workers start; the shared run deadline/tool limit and `llm_pace.py` still cap the aggregate load.
Each competitor keeps its own evaluator agents, claims and progress column. The run finishes only after all
workers finish, and results remain ordered by the founder-confirmed competitor order rather than completion
order.

## Stack (for now)

Added 2026-11-17. Decided 2026-11-21: build the agents with [Hermes Agent](https://hermes-agent.nousresearch.com/) (Nous Research, MIT licence). Its delegation was checked in a sandbox (see Delegation above). Models and services: see Runtime services below. Both must be declared in the AI Disclosure, and the models must stay open-weight or free tier.

## Fetching and saving pages (decided 2026-11-21)

- Search snippets only pick which URLs to open. The page is fetched, cleaned and saved; the LLM extracts claims into a fixed form with the exact quote; code checks the quote is in the saved page; then the evaluator agent checks the claim.
- A saved page holds the cleaned Markdown (tables kept), the raw HTML, the URL and the read time, all in Postgres. Images are not kept.
- A price shown only in an image is out of scope (decided 2026-11-22, replacing the 2026-11-21 plan to read it with a vision model). It is labelled unknown with the reason "price shown only as an image".

## Citations open the source (2026-11-21)

Clicking an inline citation opens the live page scrolled to the quote, with the quote highlighted (a text-fragment link, `#:~:text=`). No separate screenshot view. If the live page has changed, blocks, or the highlight fails, open our saved page with the quote highlighted instead.

As built in ticket #34 (2026-11-29, not yet reviewed by the user):
- The link still goes to the company's own page. Once the panel has loaded our saved page, `liveQuoteUrl` (`web/src/citation.ts`) builds the fragment from it, not from the model's quote: it finds the quote (same rules as the quote check), takes the page's own characters (curly quotes and dashes as the page has them), splits the page into blocks (lines and table cells, Markdown markers left out), and tries directives from short to long: the quote whole (one block, up to 300 characters), then `textStart,textEnd` with 1-5 words each (across blocks, or for a longer quote), each bare and then with 1-3 words of `prefix-`/`-suffix` from the same or the next block. It keeps the first whose first match on the saved page, simulated as the spec matches (any case, word boundaries, no term across blocks), is the quote. If none is, the last resort is the quote's first 1-5 words alone, with up to 3 words of the plan name or other text before it as prefix (the ticket's "price alone with the plan name"), checked the same way. Every part is percent-encoded, `-` too. Before the saved page loads, or when the quote is not on it or nothing checks out, the old fragment from the quote alone is used.
- The blocks come from our saved Markdown, not the live page's DOM: the panel only has the Markdown, and it approximates the DOM's blocks. Hidden text (a closed yearly tab) or text drawn by JavaScript can make the live page differ, so a fragment that is unique on the saved copy can still miss there.
- Not used: Google's `text-fragments-polyfill` fragment generator. It works only on the live `document` (it calls `document.createRange`, walks `document.body` and checks `window.top`), so it would need the raw saved HTML sent to the browser and rendered in our page; the panel gets only the Markdown text and never renders the untrusted page as HTML. We follow its approach (shortest unique start and end words, then context words), in our own code, so nothing new to declare.
- A quote across blocks becomes a `textStart,textEnd` range, which Chromium matches across blocks; prefix and suffix may come from the block before or after (Chromium accepts that, test case 4).
- Checked in `tests/test_text_fragments.py`: each saved fixture page is opened in Chromium at the built link, with every block spread far apart, and the start of the quote must be in view (Chromium scrolls the start of the match to the middle of the window). The old fragment, from the model's quote alone, failed four of the seven cases there (our measurement on these fixtures only): a quote over a heading and a paragraph, a table row whose first cell repeats earlier, and two quotes whose dash or curly quotes the model had straightened. A live page that differs from our saved copy (changed since, hidden tabs, rendered by JavaScript) may still not highlight.

## Module 4, later version: weekly price watch (the user likes it, 2026-11-21)

An automatic, scheduled report: a Hermes cron job re-checks the competitors every week and sends a message to Telegram or Slack only when a price changed, with the citation, and the founder confirms with a button. The gateway is only worth adding for this: founders will likely not open a dashboard every week (the team's assumption), so the alert goes where they already are. Build after the first version runs and the golden set has been scored. It needs a simple settings page: which competitors to watch, how often, and where to send alerts. Keep it much simpler than a full agent platform. The gateway belongs to this module; not built now, to keep the scope small.

## Direction questions from subagents

Subagents cannot ask the founder (`clarify` is blocked for them). When a subagent finds several possible directions, it returns the question and its options in a fixed form, and code passes them to the founder unchanged (the `relay_question` tool, through our own API, ADR 0005), with no rewording, so the relay costs no extra LLM call. Giving the subagent the whole conversation instead would cost tokens and still not let it ask. A direction question offers 2-4 options plus "Other"; the founder picks one or types an answer under "Other". Counts toward the max of 3 per run (decided 2026-11-21).

## Hermes native features (researched 2026-11-21 in the code at `a3b993b`, not decided)

- Parallel tool calls: several tool calls in one turn run at the same time when they are parallel-safe, up to 8 per batch. `web_search`, `web_extract` and `vision_analyze` are; `browser_exec`, `terminal`, `delegate_task` and `clarify` are not.
- Built-in `web_search` / `web_extract` work with no key by rotating free tiers (Exa, Parallel, Firecrawl, Keenable); results cached 20 minutes, and identical queries from parallel subagents are merged. Rate limits unverified. Could replace a separate search API; each service still has to be declared.
- `browser_exec` runs a local Chromium with `capture_screenshot()`, no key: usable for saved pages.
- Gateways: about 28 platforms (Telegram, Slack, Discord, WhatsApp, email…). `clarify` asks 1-5 questions and shows buttons where the platform has them; it could carry a human checkpoint in chat.
- Cron: scheduled runs that push to a gateway, with built-in `competitor-watch` and `price-watch` blueprints, `[SILENT]` to stay quiet when nothing changed, and `continuity=true` to compare with the last run.
- Skills: `grounded-citations` accepts a quote only if it appears word for word in the fetched page, close to our code check. `product-price-monitor` keeps the last good value when a fetch fails.
- Models: subagents share one `delegation.model`, which can differ from the main agent's model; per-task models need the `advanced-delegation` plugin. `output_schema` on a delegated task gives one retry when the output does not fit.
- Web app: Hermes' `/v1/runs` (events over SSE, plus `/approval` and `/clarify` endpoints) was a candidate; superseded by ADR 0005 (Hermes runs inside our app).
- Hermes' own guide says a free Nemotron 3 Ultra period ended in June 2026; check whether that affects the NVIDIA API catalog or only Hermes' own route. Checked 2026-11-22: NVIDIA's free status is not confirmed (docs say free for prototyping; a staff post calls it a credit-limited trial), so NVIDIA is left out of the default LLM chain. See `docs/ai-disclosure.md`.

## Runtime services (researched 2026-11-21; Scrapfly and Neon chosen 2026-11-22, the rest still candidates)

Recommended picks from one research pass. Items marked unverified were not found on an official page.

| Need | Pick | Free limits | Fallback | Watch out |
|---|---|---|---|---|
| LLM | Superseded 2026-12-04: the team runs NVIDIA's API catalog first (as the custom endpoint), then Groq, then OpenRouter `:free` (see `docs/ai-disclosure.md`). From 2026-11-22 to 2026-12-04: Groq first, then OpenRouter `:free`. Was: [NVIDIA API catalog](https://build.nvidia.com/models), Nemotron 3 Ultra | Not published; about 40 requests/min, no time limit (unverified, forum) | [OpenRouter `:free`](https://openrouter.ai/docs/api-reference/limits): 50 requests/day without buying credits; buying credits for more would break the rules. [Groq](https://console.groq.com/docs/rate-limits) gpt-oss-120b | NVIDIA's terms say "prototyping, research, development and testing purposes only"; the user judged on 2026-11-21 that a hackathon demo fits. Licence name differs between sources. Hugging Face Inference Providers is out: no free monthly credits |
| Search | [Tavily](https://docs.tavily.com/documentation/api-credits), with its AI answer turned off | 1,000 credits/month, no card | [Serper](https://serper.dev/): 2,500 queries (one-off or monthly unverified). [Brave](https://brave.com/search/api/) needs a card | 1,000/month may not last through judging; cache results and limit runs per visitor |
| Blocked pages | Plain fetch first; if blocked, [Scrapfly](https://scrapfly.io/pricing) free tier | 1,000 credits/month, renews; about 40 stealth pages/month (unverified) | [Firecrawl](https://www.firecrawl.dev/pricing), [Jina Reader](https://jina.ai/reader/) (does not get past bot checks) | Chosen 2026-11-22, replaces ScrapingBee (ADR 0004). Follow robots.txt and site terms; log each fetch; use saved pages in the demo |
| NLI model | Built for [`cross-encoder/nli-deberta-v3-small`](https://huggingface.co/cross-encoder/nli-deberta-v3-small) (ticket #4). Was: [MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli](https://huggingface.co/MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli) | Open-weight, MIT, 0.2B, runs on CPU | The large version (0.4B, ANLI 0.702 against 0.579; slower) | Scores are self-reported on the model card |
| Postgres | [Neon](https://neon.com/pricing) | 1 GB, 100 compute-hours/month, no card; scales to zero after 5 idle minutes and wakes on the next query | [Aiven](https://aiven.io/pricing) free Postgres, rebuilt by hand from the seed file | Chosen 2026-11-22. [Supabase](https://supabase.com/pricing) pauses a free project after a week idle, which would break the demo during judging |

Fallback chains (decided 2026-11-22):

- LLM, search and scraping: code tries the providers in the order in the table (as built in #9: LLM Groq then OpenRouter `:free`, NVIDIA only as an optional first endpoint; search Tavily then Hermes keyless search; fetch plain then Scrapfly once for a bot check; the live list is `docs/ai-disclosure.md`). On an error or a used-up quota it moves to the next one. When all fail, the claim is labelled unknown with the reason, or the founder is told. Each switch is logged, for the AI Disclosure and for debugging.
- Database: no automatic switch, since data written to one database would be missing from the other. Neon only; the data is exported to a seed file in the repo on a schedule, and if Neon fails the database is rebuilt on Aiven from that file by hand.

Key expiry: OpenRouter keys can be set to expire; for the others it is unverified.

Vision: not used, since prices shown only in images are out of scope (decided 2026-11-22). Kept for a later version: the main LLM does not need to read images. Hermes sends images to a separate vision model (`auxiliary.vision`) when the main one cannot. No source says Nemotron 3 Ultra takes images. Candidate: [Nemotron 3 Nano Omni](https://build.nvidia.com/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning/modelcard) (image input, up to 256k context), on the same NVIDIA catalog; free status unverified.

## Conversation

Support only five kinds of messages:

- Asking about the founder's product and customers before the run, with no search.
- Asking about direction during the search, only when the answer changes what gets searched. The agent decides how many to ask, up to 3 per run, the competitor confirmation counting as the first (0-3 only for a run started on a named page; decided 2026-11-16, backed by "Direction question limit" in `docs/research-summary.md`). Record the count per run. Untested in our domain.
- Asking the founder for a usage number a comparable bill needs. These do not count toward the 3 direction questions. (Superseded 2026-11-29: unit prices need no usage number, so the agent never asks for one.)
- Follow-up questions on results, using collected evidence first.
- Off-topic messages, with a short reply that returns to the task.

As built in ticket #14 (2026-11-22, not yet reviewed by the user):
- A finished run waits at the human checkpoint. The founder presses "I've reviewed this" (stored with no decision) or types a decision; the latest one is stored per run (`checkpoints` table) and can be changed. Follow-ups work before and after it.
- A follow-up's LLM moves down the same fallback chain as a run; each switch is logged and stored with the run it asks about (added in the batch review).
- For a follow-up, the main agent's model only picks one of three tools: `answer_from_evidence` (answer plus citation numbers from this run), `start_new_search` (a competitor's pricing page web address), or `off_topic`. Code writes the off-topic reply and the new-run reply, and drops citations that are not in the run. `POST /followups` carries the currency the founder reads unit prices in; an answer may quote a unit price in it (#38). Every follow-up is stored (`followups` table).
- A new search starts a separate run with the same product description and only the new competitor's page, so it gets fresh limits; the earlier run stays as a record. The founder opens it from the reply.
- Numbers are read one way everywhere (`numbers.py`, used by the support check and the no-price rule): "49,99" is a decimal comma, "1,299" a thousands separator.
- The no-price rule is enforced in code (`no_price.py`): a question asking what the founder should charge never reaches the model and gets a fixed reply pointing to the evidence matrix, with no number. Any model reply that advises a price, or names an amount no collected claim states, is replaced by that same reply. Both are word lists and patterns; they will miss some phrasings and may catch a harmless one.

As built in ticket #11 (2026-11-23, not yet reviewed by the user):
- A run started from a description alone (`POST /api/runs` without `competitor_url`) has the status `proposing`: the main agent, in its own Hermes session (`proposal-<run id>`), reads the knowledge base (`search_knowledge_base`), searches the web (`search_web`, the #9 search chain: Tavily, then Hermes' keyless search) and calls `propose_competitors` once with the product's tags and its candidates. Its prompt gives it every tag value in the knowledge base, so its product tags can match them. Then the run waits as `awaiting_confirmation`. No page is fetched before the founder confirms.
- Code ranks, not the model (`proposal.py`): every knowledge base company is scored by how many of its tags (what it does, customer type, pricing unit; same kind, any case) match the product's tags, not only the ones the model named. A knowledge base company's tags, pages and description come from the knowledge base. A company not in the knowledge base is kept only if web search returned its site or pricing page in this proposal (so the model cannot invent a site, though it could attach a wrong name to a listed site, such as a review site); its tags are the model's reading of the search result, unchecked, and the UI says so. Up to 3 (`MAX_COMPETITORS`; 5 until #22), most shared tags first; ties go to the companies the model named, in its order, then by name. A company sharing no tag is never proposed, since it would have no reason to show. Each proposal carries its `overlap` tags (why it was picked) and its origin (knowledge base or web search).
- The founder confirms with `POST /api/runs/{id}/competitors` (1-3 competitors, each a name and a pricing page; more is refused with 422, and the UI disables "Add competitor" at 3 with "3 is the most per run."): the proposal unchanged in one click, or with removals, additions and replacements. A competitor keeps its knowledge base id only when it is a proposal unchanged; otherwise its origin is `founder`. If the model fails or proposes nothing, the run still waits, with a note, and the founder adds competitors by hand.
- Confirming is the run's first direction question: a `direction_questions` row (kind `competitors`, options = the proposed names, answer = the confirmed names, `changed_search` true when the list differs from the proposal) is written when the proposal is shown, and `runs.direction_questions` counts the rows. So a run whose list was never confirmed still counts one question asked. #12 builds on this table and its 3-per-run cap counts these rows. A competitor reached after a run limit is not fetched.
- Settings: `TAVILY_API_KEY` (already declared) and `KEYLESS_SEARCH=off` to turn off Hermes' keyless search (on by default from the environment; off in tests).
- The price search reads confirmed competitors concurrently, with a configurable maximum of three workers,
  within the run's shared limits and each competitor's fixed tool-call share. Each competitor's claims take
  the confirmed name (so the model's "Fernly Inc." lands in the Fernly column) and its knowledge base id
  (`claims.company_id`). Label rules and unfinished-claim closure are scoped to one competitor's sources, so
  a faster worker cannot close another's claims. The time limit counts the agents' work while proposing and
  searching, not the founder's time to confirm: the search's budget starts from what proposing used (seconds
  and tool calls).
- A run started on a named pricing page (`competitor_url`, as a follow-up's new search does) skips the proposal: the founder already chose that competitor.
- Parallel tools: Hermes runs several tool calls of one turn at once only for tools in its hard-coded `_PARALLEL_SAFE_TOOLS` (`agent/tool_dispatch_helpers.py`). At startup our code rebinds that module attribute to a new set that adds `search_knowledge_base`, `search_web` and `read_page`; vendor files are not edited. Hermes reads the set only inside that module, so the rebinding takes effect; recheck when Hermes is updated. `read_page` is safe because the run budget counts under its own lock and each page address is fetched and saved once under its own lock, so two reads of one page at the same time make one saved page. Tests make the fetch and the knowledge base search wait until two calls are inside at once. Hermes also drops a repeated identical call within one turn. `record_claim` stays sequential.
- The knowledge base tool moved to its own toolset (`knowledge`), used by both the proposal and the price search; the price search's prompt now tells the main agent the knowledge base holds pricing page addresses.

As built in ticket #22 (2026-11-29, not yet reviewed by the user):
- One constant per side sets the limit to 3: `proposal.MAX_COMPETITORS` (ranking cut and the confirm endpoint's `max_length`, so a 4th is refused with 422 "List should have at most 3 items") and `MAX_COMPETITORS` in `web/src/CompetitorProposal.tsx`. The model is not told the number; code keeps the 3 best-ranked. The design preview's stub proposal now shows 3 (YourGPT and Chatfuel moved to the spares); its scripted progress mock still shows 4 companies.

## Left open after the batch review (2026-11-23)

- #10: the seed rows are not yet checked by the evaluator agent's support check; that needs a running NLI endpoint. (2026-12-08: an NLI endpoint now runs, `pricing-nli`. This note does not record whether the seed rows were checked since.)
- #11 (fixed in #11): the main agent's prompt did not mention the knowledge base.
- A `failed` run can still take a checkpoint and follow-ups. Kept on purpose: the founder can still record a decision and ask about what was collected.
- The fetch timeout is not tied to the run's deadline, so a slow fetch can push a run past 10 minutes.

## Saved pages (decided)

Applies to every page the agent or the team saves, at runtime and in the golden set. Save only pricing pages and About pages. Pricing pages include third-party pages that state a competitor's price, such as a review site, and archived copies of a pricing page (decided 2026-11-16). Remove people's names and email addresses before saving, because the rules forbid third-party personal data without a legal basis.

## Quotes by sentence number (decided 2026-11-29)

The agent no longer retypes its quote. `read_page` shows the saved page with each sentence numbered; the agent names the sentence numbers that back its claim, and code copies those sentences word for word into the quote. A model can drop or change a character when it copies, which would fail the quote check on a true claim. The quote check then becomes "those sentence numbers exist on that page"; the number check and the NLI check stay as they are and still catch a wrong sentence.

As built in ticket #27 (2026-11-29, not yet reviewed by the user): `pages.sentences` splits the saved page text line by line (a heading, list item or table row never runs into the next line, and a table row is one sentence; a Markdown table rule is skipped), then after `.`, `!` or `?` followed by a space, so an abbreviation such as "e.g." also ends a sentence. The main agent's first page, each page a page reader reads (`read_page`, #37) and a sent-back page are shown as `[n] sentence` lines. `record_claim` takes `sentences` (a list of numbers) in place of `quote`; code copies the page text from the first named sentence to the last, word for word, as the quote, so the citation panel still finds it. Refused with the reason, and not recorded: a number not on the page, numbers that are not next to each other (a quote must be one run of text for the panel to highlight it), or more than 5 sentences (the NLI model reads at most 512 tokens). The support check is unchanged: the quote check still runs and now always passes; the number check and NLI still catch a wrong sentence. In tests the fake model may still write a `quote`: `cited` in `conftest.py` turns it into the numbers of the sentences that hold it, as a model reading the page would, and fails the test when none do (a page a page reader was shown counts as read in that test, so older scripts that record from a `read_page` page in the main agent still cite it); a test of a wrong or missing sentence names `sentences` itself.

## Long pages are cut before the agent reads them (bug #36, 2026-11-29)

Groq's free tier caps a model at 8,000 tokens per minute, and the 2026-11-29 real run sent whole pricing pages: one request alone was 8,100 to 12,500 tokens, so Groq refused it (HTTP 413) and 2 of 3 competitors ended unknown. Now `pages.excerpt` shows the agent at most `PAGE_CHARS` (12,000 characters, about 3,000 tokens) of a page. When a page is longer, it keeps, in this order while they fit: every sentence with an amount of money and the 2 sentences on each side, the headings, then sentences with pricing words. Kept sentences keep their own numbers, so `record_claim` cites them as before, and a `... (N sentences left out)` line marks each gap. The saved page, the quote check and the citation panel still use the whole page. Measured on the saved pages of that run: Tidio 28,540 → 8,260 characters, Intercom 15,458 → 7,148, every line with a price kept. Not yet measured: whether a whole run now stays under the per-minute cap, since each request also carries the prompt, the tools and the conversation so far.

## Later, if time allows

- Programmatic tool calling (decided 2026-11-29: not now). Hermes has it (`execute_code` in `tools/code_execution_tool.py`): the model writes a Python script that calls tools, and only the script's output returns to it, so a chain of dependent steps costs one model call. Its allowed tools are a fixed list (`SANDBOX_ALLOWED_TOOLS`, `_TOOL_STUBS`) without ours; we could patch them in at start-up, as `_ensure_hermes` already does for `_PARALLEL_SAFE_TOOLS`. Revisit only if real runs use up the free model quota.

- A line in the comparable bill for what a human doing the same work would cost, since buyers compare AI agents with hiring. Not in the first version. (Superseded 2026-11-29: unit prices replaced the comparable bill.)

## Golden set


- Include all four failures from `docs/problem-statement.md`, plus normal correct cases.
- Include comparable bill cases with hand-worked answers: mixed pricing units, a conflicting price, and an unknown price. (Superseded 2026-11-29: these are now unit price cases.)
- Include one case where most claims are company-claimed or unknown.
- Later version: decisions with planted flaws for the debate test.
- Use saved copies of pages, because live prices change.
- Keep it small. AI can draft questions and find material. A team member must confirm the answers.
- Planted traps in saved pages give answers we control, including quotes that do not support their claim (for the evaluator agent's measure).

Decided 2026-11-22 (draft cases: https://claude.ai/artifact/JzF1STwfNHAAyrMHympnej):
- Mostly real queries on real pages: run a real query once, save every page the system reads, and a team member writes the right answers from those saved pages. Later test runs use the saved pages, so answers stay fixed and scores compare.
- Planted-trap pages we write ourselves only for the 5-6 cases that real pages rarely show: an unsupported or made-up quote, a price only in an image, two official pages that disagree, an archived copy with an old price.
- One test founder for every comparable bill case: an AI support agent for SaaS, with a typical customer of 5,000 tickets, 3 seats and 2,000 voice minutes a month. Bills are worked out by hand from that. (Superseded 2026-11-29: unit prices need no typical customer.)
- The user picks the real pages while testing about 20 pricing pages for blocking.
