# Problem Statement

Status: draft. Items marked `[to be measured]` or `[to be tested]` have no evidence of our own yet.

## Target founder

Early-stage founders who sell AI agent products to other companies.

## Decision

The founder is setting launch pricing: the pricing unit and the price. They need to see how competitors price their products first. What each plan includes (limits, seats, key features) is checked too, because it shapes what the price buys (decided 2026-11-22). Competitors' wider positioning is shown as context only.

The agent gives evidence. The founder decides. The agent does not recommend a price, because the competition wants the founder to keep the decision.

## Problem

Sources were opened and checked on 2026-11-15 unless marked otherwise. Vendor studies come from companies that sell pricing or billing software.

1. **Founders check competitor pricing late, and often copy it.** The most common answer in one founder's informal survey of 30+ SaaS founders was "We check when we're about to change our own pricing." A commenter adds: "Price gets set once, usually by copying whoever looks successful". A solo founder spends "2-3 hours" every Monday checking competitor sites and found Crayon and Klue too expensive at "$2,500+/month". All three are self-reports from people building their own tools ([post 1](https://www.indiehackers.com/post/i-talked-to-30-saas-founders-about-competitor-pricing-built-an-mvp-still-at-0-users-heres-what-i-learned-7c77edc074), [post 2](https://www.indiehackers.com/post/does-anyone-else-waste-hours-every-monday-checking-competitor-websites-842cacf3b5), read by a team member in a phone browser because the site blocks automated access).
2. **AI research tools often cite sources that do not support their claims.** Deep research agents reached 40-80% citation accuracy ([DeepTRACE](https://arxiv.org/abs/2509.04499)), and 3-13% of citation URLs likely never existed ([Rao, Wong and Callison-Burch](https://arxiv.org/abs/2604.03173)). Both are preprints. So the founder still has to check each source by hand. `[to be measured]`
3. **AI agent prices are hard to compare and change often.** 95% of 80 AI agent companies combine several pricing mechanisms ([Orb](https://www.withorb.com/blog/2026-state-of-ai-agent-pricing-models-trends-and-whats-working), vendor). The top 500 SaaS and AI companies made more than 1,800 pricing changes in 2025, 3.6 each ([Growth Unhinged with PricingSaaS](https://www.growthunhinged.com/p/2025-state-of-saas-pricing-changes), vendor data). For example, some charge [per seat plus credits](https://www.lindy.ai/pricing), others [per minute](https://www.retellai.com/pricing), and some [publish no price](https://relevanceai.com/pricing) (examples not rechecked).
4. **Many prices are not public, and AI tools fill the gap with made-up numbers.** 58% of 1,466 early-stage AI startups have no pricing page ([Schematic](https://schematichq.com/blog/ai-pricing-statistics), vendor). Nearly 20% of AI research agent errors were invented content ([The Decoder on an Oppo study](https://the-decoder.com/ai-research-agents-would-rather-make-up-facts-than-say-i-dont-know/)).

## Failures to prevent

General AI tools may make these four mistakes. `[to be tested]`

These failures decide what the golden set tests. Revisit them after the first test run, and expect changes.

| Failure | Example | Correct behaviour |
|---|---|---|
| Treats marketing as fact | Repeats a company's "#1 leader" claim as true | Label it company-claimed |
| Uses outdated information | Reports $29 after the price rose to $49 | Show the newer price with its own label, and keep the old one as a note labelled outdated, with its source and date |
| Hides a conflict | Reports only one of two differing sources, or shows both with no flag | Show both and label it conflicting |
| Pretends to know | Guesses a price when the page says "Contact sales" | Label it unknown |

## Objective

Help the founder decide launch pricing faster than checking by hand, while the founder keeps the decision.

| Objective | Answers problem |
|---|---|
| **Trustworthy**: every claim has a source, or a recorded reason when none could be read, and one label (verified, company-claimed, outdated, conflicting or unknown). When a value cannot be found, label it unknown and say why | 2, 4 |
| **Comparable**: turn each competitor's prices into unit prices, what one unit of each pricing unit costs | 3 |
| **Fast, founder decides**: take less time than doing it by hand, review included. The founder controls the competitor search at the confirmation checkpoint and may record judgments on conflicts. The agent sets no price | 1 |

Unit prices use only prices in the evidence matrix. Competitors whose unit price is unknown stay listed, with the reason. `[to be tested]`

## What we will measure

Targets stay open until we have baseline results from manual work and existing AI tools. Grounding is the deliberate exception: its target is none, because any break breaks a rule.

| Area | Measure |
|---|---|
| Verified | Share of verified labels that are correct, and share of claims whose source really supports them |
| Company-claimed | Share of claims no independent source settles that are labelled company-claimed |
| Outdated | Share of outdated claims caught |
| Conflicts | Share of real conflicts found, and share of reported conflicts that are real |
| Unknown | Share of unavailable prices labelled unknown, number of made-up prices, and number of claims wrongly labelled unknown |
| Unit prices | Share of unit prices that match a hand-worked answer, kept apart from wrong prices read from pages. Unknown unit prices, and conflicts with a low and a high unit price, handled as the rules in `docs/features.md` say |
| Grounding | Number of runs where the agent or a debate side names a price, or cites anything outside the evidence matrix. Target: none |
| Debate (later version, not measured in the first version) | Planted traps in a decision that the opposing side finds, and labels a side misuses, compared with a single AI critic on the same cases |
| Time saved | Manual time against agent time, including human review, on the same task |
| Evaluator agent | On planted traps in the golden set (a quote that does not support its claim), the share it catches, and the number of correct claims it wrongly rejects (decided 2026-11-21) |
| Knowledge base | Share of 20 randomly picked rows that match their source page, checked once before the contest (decided 2026-11-21) |
| Direction questions | Number asked per run, and how many of them changed what was searched; a question that changed nothing was not needed (decided 2026-11-21) |

Time saved is estimated from published per-step times (decided 2026-11-15). The method and sources are in `docs/research-summary.md` under "Time saved estimates". A timed run by a team member is the fallback, and can calibrate the estimate later. Review time always counts as agent time. On 2026-11-17 we decided the manual side stays this cited estimate; the agent side is our own measurement. Decided 2026-11-22: a team member also times one manual check of 3 competitors' prices (5 until 2026-11-29, when a run dropped to at most 3), because the judging criterion asks whether the saving is "credible and measured"; the cited estimate stays as support.

## Evidence still needed

- Known limit: only conflicting claims get a review card, and people rarely open citations (Ding 2025 in `docs/research-summary.md`), so other claims may go unchecked. Every claim's citation opens the exact quote, and the demo shows one being checked. No separate spot-check step.
- Known limit: team members stand in for founders in every test, so whether founders find the output useful cannot be shown.
- Founder pain rests on self-reports in two forum posts. No independent founder survey found, and the team has no founder access, so founder demand stays unproven.
- Run existing AI tools on the golden set and score all four failures, using the same questions as our agent.
- Check that the output is still useful when many claims are company-claimed or unknown.
