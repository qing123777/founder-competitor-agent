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

**Bot check**:
A site's test for automated visitors, such as a Cloudflare challenge. A login wall is not a bot check.
_Avoid_: Firewall, captcha, when the whole check is meant

**Scraping API**:
A paid-or-trial service, such as ScrapingBee, that fetches a page through home IP addresses and a real browser so it passes bot checks. Declared in the AI Disclosure.
_Avoid_: Proxy, crawler

**Paste box**:
A small text box, opened by a button next to an unknown claim, where the founder pastes page text, uploads a screenshot or types a number. What they enter is a founder-entered value.
_Avoid_: Main input

**Founder-entered value**:
A price the founder enters in the paste box. It may be a guess, so it is not a claim and gets no label. It is shown as "entered by founder", and a bill using it says so.
_Avoid_: Pasted claim

**Access state**:
Whether a source could be read: readable, JavaScript only, blocked, or contact sales. It belongs to the source, not the claim; an unknown claim shows its source's reason. A page that needs a login is blocked, with the reason "needs login".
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
Two usable sources disagree and neither clearly replaces the other.
_Avoid_: Contradiction

**Unknown**:
No source that can settle the claim could be read. The reason is shown next to the label, with any third-party figure or old value found. It is a valid answer, not a failure.
_Avoid_: Missing, N/A

## Pricing

**Pricing unit**:
What a price is charged per, such as seat, minute or credit.
_Avoid_: Pricing model, when only the unit is meant

**Market price range**:
The lowest and highest comparable bills among the competitors compared. It describes the market and does not suggest a price.
_Avoid_: Recommended range

**Typical customer**:
The founder's description of one usual buyer's monthly usage, such as 5,000 support tickets a month. Only the founder sets it.
_Avoid_: Persona, simulated buyer

**Comparable bill**:
What the typical customer would pay one competitor per month, worked out from that competitor's public prices. It describes the market and does not suggest a price.
_Avoid_: Normalized price, estimate, recommended price

## Review

**Evidence matrix**:
A table with one row per kind of information and one column per competitor, where each cell shows a claim's label and links to its sources.
_Avoid_: Dashboard, knowledge graph

**Direction question**:
A question the agent asks the founder during the search, only when the answer changes what gets searched. The agent decides how many, at most 3 per run.
_Avoid_: Clarifying question

**Human checkpoint**:
A point where the founder reviews, challenges or validates the agent's output before any decision. Review cards, the debate, and reviewing the evidence matrix and comparable bills before pressing "I've reviewed this" are checkpoints (decided 2026-11-16).
_Avoid_: Approval step

**Review card**:
A prompt that shows the founder one claim needing judgment, with its sources side by side, and asks which source they trust or whether to leave it in doubt.
_Avoid_: Alert, notification

**Debate**:
Two AI agents argue for and against the founder's decision, citing only claims and comparable bills already in the evidence matrix. The founder judges.
_Avoid_: Mock court, buyer simulation

**Decision record**:
The founder's decision and reason, or a note that they reviewed without deciding; what they decided on each review card and in the debate; and the evidence behind each.
_Avoid_: Recommendation, report

## Testing

**Grounding**:
The rule that the agent and debate sides cite only claims and comparable bills in the evidence matrix, and never name a price.
_Avoid_: Faithfulness

**Single AI critic**:
One AI that lists weaknesses in the founder's decision, used as the baseline the debate is compared with.
_Avoid_: Judge

**Planted trap**:
A deliberate error placed in a saved page or a test decision, whose right answer the team knows in advance.
_Avoid_: Fake data, when a trap is meant

**Checker**:
An extra step that looks for another source to settle a claim, run only under fixed rules.
_Avoid_: Judge, verifier

**Golden set**:
Test questions with answers confirmed by a team member, used only to score the system.
_Avoid_: Ground truth, benchmark, when the team's own test set is meant
