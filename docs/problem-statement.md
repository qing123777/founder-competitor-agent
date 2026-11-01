# Problem Statement

Status: draft. Items marked `[to be measured]` or `[to be tested]` have no evidence of our own yet.

## Target user

Early-stage founders who sell AI agent products to other companies.

## Decision

The founder is setting or changing their positioning and price. They need to see how competitors position and price their products first.

The agent gives evidence. The founder decides. The agent does not recommend a price, because it does not know the founder's costs or customers.

## Problem

AI has made finding competitor information much faster. The hard part now is checking whether that information is true, current and backed by a source, or whether the AI made it up. `[to be tested]`

This check still takes founders time, so a fast AI answer may not save as much time as it appears to. `[to be measured]`

AI agent pricing makes this harder. Some companies charge per seat, others per minute or by credits, and some publish no price at all.

## Failures to prevent

General AI tools may make these four mistakes. `[to be tested]`

| Failure | Example | Correct behaviour |
|---|---|---|
| Treats marketing as fact | Repeats a company's "#1 leader" claim as true | Label it company-claimed |
| Uses old information | Reports $29 after the price rose to $49 | Label it outdated and show the date |
| Hides a conflict | Reports only one of two differing sources | Show both and label it conflicting |
| Pretends to know | Guesses a price when the page says "Contact sales" | Label it unknown |

## Objective

Give founders a sourced comparison of competitors' positioning and pricing. It labels each claim as verified, company-claimed, outdated, conflicting or unknown, so the founder can review it faster than checking by hand.

Price ranges show only what the market publishes. They are grouped by pricing unit and list the companies with no public price.

## What we will measure

Targets stay open until we have baseline results from manual work and a general AI tool.

| Area | Measure |
|---|---|
| Marketing claims | Share of company claims correctly labelled company-claimed |
| Old information | Share of outdated claims caught |
| Conflicts | Share of real conflicts found, and share of reported conflicts that are real |
| Unknown information | Share of missing prices labelled unknown, and number of made-up prices |
| Time saved | Manual time against agent time, including human review, on the same task |

Manual time will use published estimates as a reference, plus a timed run with 2-3 people.

## Evidence still needed

- No independent founder survey found. Interview 5-10 founders if possible.
- Run a general AI tool on a set of AI agent companies and compare its prices with pages checked by hand.
- Check that the output is still useful when many claims are company-claimed or unknown.
