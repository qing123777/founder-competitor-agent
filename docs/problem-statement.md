# Problem Statement

Status: draft. Items marked `[to be measured]` or `[to be tested]` have no evidence of our own yet.

## Target founder

Early-stage founders who sell AI agent products to other companies.

## Decision

The founder is setting or changing their positioning and price. They need to see how competitors position and price their products first.

The agent gives evidence. The founder decides. The agent does not recommend a price, because the competition wants the founder to keep the decision.

## Problem

AI has made finding competitor information much faster. The hard part now is checking whether that information is true, current and backed by a source, or whether the AI made it up. `[to be tested]`

Many tools now attach sources, but checking those sources is still left to the founder. This check takes time, so a fast AI answer may not save as much time as it appears to. `[to be measured]`

AI agent pricing makes this harder. Some companies charge [per seat plus credits](https://www.lindy.ai/pricing), others [per minute](https://www.retellai.com/pricing), and some [publish no price](https://relevanceai.com/pricing).

## Failures to prevent

General AI tools may make these four mistakes. `[to be tested]`

These failures decide what the golden set tests. Revisit them after the first test run, and expect changes.

| Failure | Example | Correct behaviour |
|---|---|---|
| Treats marketing as fact | Repeats a company's "#1 leader" claim as true | Label it company-claimed |
| Uses outdated information | Reports $29 after the price rose to $49 | Label it outdated and show the date |
| Hides a conflict | Reports only one of two differing sources, or shows both with no flag | Show both and label it conflicting |
| Pretends to know | Guesses a price when the page says "Contact sales" | Label it unknown |

## Objective

Give founders a sourced comparison of competitors' positioning and pricing. It labels each claim as verified, company-claimed, outdated, conflicting or unknown, so the founder can review it faster than checking by hand and catch more of the failures above than with existing AI tools. `[to be tested]`

Price ranges show only what the market publishes. They are grouped by pricing unit and list the companies with no public price.

## What we will measure

Targets stay open until we have baseline results from manual work and existing AI tools.

| Area | Measure |
|---|---|
| Verified | Share of verified labels that are correct, and share of claims whose source really supports them |
| Company-claimed | Share of claims no independent source settles that are labelled company-claimed |
| Outdated | Share of outdated claims caught |
| Conflicts | Share of real conflicts found, and share of reported conflicts that are real |
| Unknown | Share of unavailable prices labelled unknown, number of made-up prices, and number of claims wrongly labelled unknown |
| Time saved | Manual time against agent time, including human review, on the same task |

Manual time will use published estimates as a reference, plus a timed run by a team member. Agent time will be measured on the same task, including human review.

## Evidence still needed

- No independent founder survey found. The team has no founder access for now, so founder demand stays unproven.
- Run existing AI tools on the golden set and score all four failures, using the same questions as our agent.
- Check that the output is still useful when many claims are company-claimed or unknown.
