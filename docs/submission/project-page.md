# Devpost project page — English draft

Status: submission draft. Replace every `[TEAM INPUT]` before publishing. Do not copy the bracketed notes to
Devpost.

## Project name

`[TEAM INPUT: final product name]`

## One-line description

An evidence-first agent that helps founders compare AI-agent competitors' pricing without recommending what
the founder should charge.

## Inspiration

Founders setting launch pricing often open several competitor sites, translate unlike pricing units, and
decide which figures are current. General research agents can speed up the search, but a citation is useful
only when its page actually supports the claim. We built this project around a stricter promise: show the
evidence, label uncertainty, and leave the pricing decision to the founder.

## What it does

The founder describes an AI-agent product. The main agent proposes relevant competitors and pauses at a human
checkpoint. The founder confirms up to three before the pricing investigation continues.

For each confirmed competitor, the system reads public pricing material, saves a copy, extracts claims, and
hands them to evaluator agents. The finished result includes:

- an evidence matrix with `verified`, `company-claimed`, `outdated`, `conflicting`, or `unknown` labels;
- citations that open the saved source at the exact supporting passage;
- unit-price calculations that compare only equivalent pricing units;
- editable review cards when official sources disagree; and
- evidence-grounded follow-up questions that are checked so they do not recommend a price.

The agent never chooses a launch price. Its job is to make the evidence faster to inspect.
The default Basic view keeps the decision-relevant summary visible, while an Advanced view reveals the full
claim, source, calculation, usage, and diagnostic detail when the founder wants it.

## How we built it

The web application uses React and FastAPI with Postgres for runs, saved sources, claims, review decisions,
progress events, and usage. Hermes Agent runs the main and evaluator workflows. Read-only search and page tools
may run in parallel, while model calls are paced to respect free-tier limits. A separately hosted, open-weight
DeBERTa NLI model checks whether a saved quote supports a claim. Deterministic code applies evidence labels,
settles conflicts, and calculates unit prices.

The runtime uses free or open-weight resources only. The full provider and library inventory is in
[`docs/ai-disclosure.md`](../ai-disclosure.md).

## Challenges

- Pricing pages are irregular, dynamic, and sometimes protected by bot checks.
- Official pages can disagree without dates that establish which is newer.
- Parallel evaluator agents must stay inside strict free-tier request limits.
- A useful result must expose uncertainty without overwhelming the founder.
- Comparing seats, conversations, minutes, credits, and outcomes requires unit-specific calculations rather
  than one misleading market average.

## Accomplishments

- The founder, not the agent, chooses which competitors enter the investigation.
- Every displayed claim is tied to a saved source or an explicit reason it remains unknown.
- Conflicting official evidence remains visible instead of being silently resolved.
- The system records model/tool usage per run and exposes it in the interface.
- A reproducible offline evaluation harness covers evidence labels, retrieval, citation support, fabricated
  prices, evaluator traps, and unit prices.

## What we learned

Reliability is not one model prompt. It requires preserving source identity, saving what was actually read,
checking support separately from extraction, applying deterministic conflict rules, and making the human's
choice visible without relabelling it as verified.

We also learned that more concurrency is not automatically faster on free tiers. The system limits parallel
evaluators and paces requests rather than sending a burst that providers reject.

## Results

Three deployed operational smoke runs completed against official Tidio, Callin.io and Rasa pricing pages with
no provider switch or run error. Median total time was 404.7 seconds, median time to first claim was 213.6
seconds, and the median run returned 22 claims using 52 model calls, 77 tool calls and 21 NLI checks. The
workloads differed and ranged from 51.7 to 441.9 seconds, so this is a small operational sample—not an accuracy,
time-saved or controlled concurrency result. Raw reports and failed-attempt notes are documented in
[`docs/performance.md`](../performance.md).

The 25-case product-evaluation review queue has also had its routing URLs checked: 20 were directly reachable,
3 redirected successfully, and 2 still need discovery. Reachability is not ground truth, so none of these cases
will be scored until a teammate confirms the saved evidence. See
[`evaluation/drafts/README.md`](../../evaluation/drafts/README.md).

- Time saved: `[TEAM INPUT: measured manual time, agent time including review, and calculated saving]`
- Product-specific golden set: `[TEAM INPUT: confirmed case count and scored results]`
- Established benchmark: `[TEAM INPUT: AVeriTeC split/configuration and results]`
- Separate component diagnostics: `[TEAM INPUT: exact completed subsets/results for FinDER, BrowseComp-Plus and
  Fin-Fact, or state that no system result exists]`

Until those measurements are filled, this section makes no performance claim.

## Responsible AI and human judgment

The agent uses public company material found by web search. It is designed to say
unknown when evidence is missing, and it keeps archived or third-party figures visibly separate from verified
current prices. The human confirms competitors, may resolve conflicts, and makes the final pricing decision.

Known limitations include English-first prompts, competitor tags that are the model's unchecked reading of
search results, inaccessible or image-heavy pages, stale archives, provider outages, and imperfect source-support
classification. See [`docs/submission/responsible-ai.md`](responsible-ai.md) for the complete disclosure.

## Try it

- Demo: <https://pricing-app-4moo.onrender.com>
- Repository: `[TEAM INPUT: public repository URL after visibility is changed]`
- Video: `[TEAM INPUT: YouTube or Vimeo URL]`

The free Render services sleep when idle, so the first visit can take about a minute to wake.

## What's next

Confirm and score the real pricing golden set, run the frozen external benchmark subsets without tuning on
their held-out labels, collect a controlled fixed-input performance comparison, and test the workflow with
founders outside the team.
