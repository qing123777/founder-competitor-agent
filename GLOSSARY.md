# Founder Competitor Agent

Language for an agent that helps early-stage AI agent founders compare competitors, mainly on pricing, with every claim sourced and labelled.

## People and decisions

**Founder**:
An early-stage founder who sells an AI agent product to other companies.
_Avoid_: User, small business owner

**Decision**:
The founder's launch pricing for their own product: the pricing unit and the price. Only the founder makes it. Positioning appears in the evidence matrix as context, not as part of the decision.
_Avoid_: Recommendation

## Evidence

**Claim**:
One statement about a competitor's pricing, positioning, product status or company size, such as "Team plan costs $49.99 per seat per month".
_Avoid_: Fact, insight

**Source**:
The page or document a claim comes from, with the date it was read.
_Avoid_: Citation, when it means the page itself

**Citation**:
The marker shown inline next to a claim, with its label, that opens the source and the exact quote supporting the claim.
_Avoid_: Reference, footnote

**Official page**:
A page on the competitor's own website, such as its pricing or About page.
_Avoid_: First-party source

**Third-party source**:
Any source not published by the competitor, such as a review site or news article.
_Avoid_: External source

**Saved page**:
Our own copy of a page the agent fetched: cleaned text with tables, raw HTML, URL and read time. Citations, the evaluator agent and the golden set use it.
_Avoid_: Snapshot, when our own copy is meant

**Archived copy**:
An old copy of a page kept by someone else, such as a web archive. Only an archived copy of an official page gives an unknown claim, with the old value shown.
_Avoid_: Snapshot, old copy

**Bot check**:
A site's test for automated visitors, such as a Cloudflare challenge. A login wall is not a bot check.
_Avoid_: Firewall, captcha, when the whole check is meant

**Scraping API**:
A service on a free tier, such as Scrapfly, that fetches a page through home IP addresses and a real browser so it passes bot checks. Declared in the AI Disclosure.
_Avoid_: Proxy, crawler

**Provider switch**:
A move from one free service to the next in its fallback order, for the language model, search or fetching, after an error or a used-up quota. Each run records its switches, with the reason (decided 2026-11-22), including those of its follow-ups. Exception in code: an evaluator agent's LLM switches are not recorded, since Hermes builds it without the callback that reports them; only Hermes' own log notes them.
_Avoid_: Failover, retry

**Access state**:
Whether a source could be read: readable, JavaScript only, blocked, contact sales, or unreachable. It belongs to the source, not the claim; an unknown claim shows its source's reason. Blocked means the site turned the agent away: a bot check that still failed after the scraping API retry, a page that needs a login (reason "needs login"), or a site that asks agents not to read the page. Unreachable means the page could not be got at all, with nobody refusing: no such page, the site did not answer, or no copy was available to read (decided 2026-11-22). JavaScript only means the page came back but holds no text without running its scripts, which we never do (since 2026-12-02).
_Avoid_: Status, when access is meant

## Claim labels

**Verified**:
The claim matches a source that can settle that kind of fact. A company's own pricing page can settle its list price, but not whether it is the market leader.
_Avoid_: True, confirmed

**Company-claimed**:
The company says it, and no independent source settles it, such as "#1 leader".
_Avoid_: Marketing claim

**Outdated**:
The claim was true at an earlier date and a newer source replaces it.
_Avoid_: Stale, old

**Conflicting**:
Two usable sources disagree and neither clearly replaces the other. Values from one page are tiers or variants, never a conflict with each other (decided 2026-12-15, ADR 0009).
_Avoid_: Contradiction

**Unknown**:
No source could settle the claim: for example none could be read, none supports it, only third-party sources or an old archived copy exist, the price is shown only as an image, the search hit its 3-round cap, or the run hit its time or tool call limit. The reason is shown next to the label, with any third-party figure or old value found. It is a valid answer, not a failure. The founder cannot fill it in; there is no paste box (decided 2026-11-21).
_Avoid_: Missing, N/A

## Pricing

**Pricing unit**:
What a price is charged per, such as seat, minute or credit.
_Avoid_: Pricing model, when only the unit is meant

**Unit price**:
What one unit of a pricing unit costs on one plan: the plan's monthly price divided by the usage it includes (a $49 plan with 1,000 conversations is $0.049 per conversation), or a pay-as-you-go price as listed. Worked out by code, never by a model, only from claims in the evidence matrix. A conflicting price gives a low and a high unit price unless the founder picked a source on its review card; an unknown price gives an unknown unit price, with the reason. It describes the market and does not suggest a price. Replaces the comparable bill: the founder gives no usage (decided 2026-11-29). The founder can read unit prices and ranges in another currency, converted at the run day's reference rate and shown with it; the evidence matrix is never converted (decided 2026-11-29, ADR 0006).
_Avoid_: Comparable bill, normalized price, estimate, recommended price

**Market price range**:
For one pricing unit, the lowest and highest unit prices among the competitors that charge by it, using only the unit prices that could be worked out, and saying how many competitors those are ("known for 2 of 3"). Unit prices are compared only within the same pricing unit. Competitors with an unknown unit price are listed apart, with the reason. It describes the market and does not suggest a price (decided 2026-11-29). Shown only for a unit where two or more competitors have a known unit price; units that mean the same ("user", "user per month") count as one (decided 2026-12-15).
_Avoid_: Recommended range

**Inclusion**:
One thing a plan includes, stored as its own claim: included usage (in a paid plan), a free quota, or a seat limit, each with an amount and unit; or a key feature, one line of text with no amount. At most 2 key features per plan, picked for their overlap with the founder's product (ticket #7; 5 until #30).
_Avoid_: Plan details, entitlement

## Review

**Evidence matrix**:
A table with one row per kind of information and one column per competitor, where each cell shows a claim's label and links to its sources.
_Avoid_: Dashboard, knowledge graph

**Run**:
One request from the founder and the search and checks it starts, ending with an evidence matrix. A follow-up answered from the evidence already collected stays in the same run. A request that needs new search, such as adding a competitor, starts a new run with fresh limits (decided 2026-11-21).
_Avoid_: Session, job

**Progress event**:
One step in a run, with a plain caption for the founder. Most are steps an agent takes with a claim: found (main agent), handed to the evaluator agent, checking, sent back to the main agent, labelled. Tool steps have no claim: each tool call while the main agent proposes competitors (#32) or searches a competitor (#41). Stored in Postgres and streamed to the run page, which shows them as a pipeline (tickets #13, #41).
_Avoid_: Log, trace

**Follow-up question**:
A message the founder sends after a run about its evidence. The model only picks the kind of reply: an answer from the evidence already collected, a new search, or off-topic. Code checks the answer for price advice (the no-price rule), then the page types it out word by word. A new search starts a new run.
_Avoid_: Chat, query

**Outside scope**:
A product that is clearly not an AI agent product. The run ends after the proposal with a plain "outside what I cover" note and no competitor search (decided 2026-12-08). Since 2026-12-15 the scope gate decides this before any web search; the main agent's own reading is the second check (ADR 0010).
_Avoid_: Rejected, invalid product

**Usage per run**:
What a run used, stored with it (#43): model requests and tokens per model, tool calls per tool, and calls to outside services such as search, fetching and NLI. A follow-up's usage counts to its run. Shown in the run page's "Usage" card.
_Avoid_: Cost, billing

**Direction question**:
A question the agent asks the founder during a run, only when the answer changes what gets searched. It offers 2-4 options to click, all equal (none marked recommended), plus "Other" to type. Confirming the competitor list counts as one. The agent decides how many, at most 3 per run; code refuses the next one. A question an evaluator agent raises reaches the founder word for word. Each one records whether the answer changed the search (the answer differs from what the agent would have done without asking), and the founder's waiting time is not counted in the run's time (decided 2026-11-23).
_Avoid_: Clarifying question

**Human in the loop**:
Any point in a run where the founder takes part: answering direction questions, confirming the competitor list, and every human checkpoint. A human checkpoint is the kind that reviews output before a decision.
_Avoid_: Human step

**Human checkpoint**:
A point where the founder reviews, challenges or validates the agent's output before an external action. The competitor proposal is the current workflow's checkpoint: the founder confirms, replaces or removes the proposed companies before any pricing search starts (changed 2026-12-10). Review cards remain human judgments but there is no second final sign-off step. The debate will be another checkpoint in a later version.
_Avoid_: Approval step

**Review card**:
A prompt that shows the founder one fact that official pages disagree on, with one side per source, and asks which source they trust, whether to leave it in doubt (the default), or whether it is not a real conflict (both values are right; they then show as "your call", never verified, ADR 0009). Only conflicting claims get a card; the answer can be changed later.
_Avoid_: Alert, notification

**Debate**:
Two AI agents argue for and against the founder's decision, citing only claims and unit prices already in the evidence matrix. The founder judges.
_Avoid_: Mock court, buyer simulation

**Decision record**:
The founder's answers on review cards and, in a later version, the debate; and the evidence behind each. Legacy runs may also contain the removed final sign-off receipt.
_Avoid_: Recommendation, report

## Testing

**Grounding**:
The rule that the agent and debate sides cite only claims and unit prices in the evidence matrix, and never name a price.
_Avoid_: Faithfulness

**Single AI critic**:
One AI that lists weaknesses in the founder's decision, used as the baseline the debate is compared with.
_Avoid_: Judge

**Planted trap**:
A deliberate error placed in a saved page or a test decision, whose right answer the team knows in advance.
_Avoid_: Fake data, when a trap is meant

**Main agent**:
The agent that talks with the founder, searches the web, and hands each claim to the evaluator agent to check.
_Avoid_: Search agent, orchestrator

**Page reader**:
A short agent conversation that reads one page the main agent opened and records that page's claims, so the main agent's conversation never holds the page text. The main agent hears back only what was recorded (decided 2026-11-30, #37).
_Avoid_: Sub-agent, reader agent

**Send-back**:
The evaluator agent returns a claim to the main agent because another source disagrees with it; the main agent then reads that source once and records what it says. A claim is sent back at most once. Code counts the send-backs per claim, not Hermes' `delegate_task` calls, since the models never see that tool (decided 2026-11-23). A new claim gets its own count.
_Avoid_: Retry, escalation

**Evaluator agent**:
An agent, separate from the main agent, that checks each claim the main agent finds. It confirms the quote supports the claim (code, plus an NLI model when the value is not word for word in the quote), and, under fixed rules, looks for another source to settle it (decided 2026-11-21).
_Avoid_: Evaluator (alone), checker, judge, verifier

**Module 1**:
The search-and-check part of a run: the main agent and the evaluator agent, ending with labelled claims.
_Avoid_: Agentic RAG, when the whole module is meant

**Module 2**:
The review part of a run: the evidence matrix, review cards and unit prices, which the founder reviews.

**Module 3**:
The debate, in a later version.

**Module 4**:
The weekly price watch, in a later version: a scheduled re-check that alerts the founder only when a competitor's price changed.

**Golden set**:
Test questions with answers confirmed by a team member, used only to score the system.
_Avoid_: Ground truth, benchmark, when the team's own test set is meant
