# Scout

**See what your competitors charge, with every price checked and linked to its source.**

## The problem

A founder building an AI-agent product needs to know what similar products charge before setting a price. Doing
that by hand means searching, opening every pricing page, throwing out old or wrong figures and lining up prices
that are billed in different ways (per seat, per conversation, per minute, monthly or yearly). It takes about an
hour for three competitors, and AI search does not remove the checking. See the Time-Saved Report.

## What Scout does

| Step | Scout | The founder |
|---|---|---|
| 1. Describe | Reads a one-sentence product description and checks it is an AI-agent product | Types the description |
| 2. Find competitors | Searches the web, checks each link works, ranks up to three by how much they have in common | – |
| 3. **Human checkpoint** | Waits. Nothing is priced yet | Keeps, swaps or removes competitors, then confirms |
| 4. Check prices | One agent reads each pricing page and saves it; a second agent checks every fact against the saved page | Can leave the page; the run goes on |
| 5. Results | Shows each competitor's plans and prices, an evidence table with a label on every fact, and unit prices for the same unit | Opens any source, settles conflicting prices, asks follow-up questions |

Every fact carries a label: **verified**, **company-claimed**, **outdated**, **conflicting** or **unknown**. A
citation opens the exact sentence on the saved page. When Scout can't prove a price, it says "unknown" instead of
guessing.

**Scout never tells the founder what to charge.** The rule is enforced in code, not only in the prompt.

## How it's built

React and FastAPI, with Postgres for runs, saved pages and usage. Hermes Agent runs the main and evaluator
agents. A small open-weight model (DeBERTa NLI) checks that a quote supports a claim. Plain code applies the
labels, settles conflicts and does the unit-price maths. Everything runs on free tiers and open-weight models:
see the AI Disclosure.

## Responsible by design

Scout reads only public pages, follows `robots.txt`, never logs in, and skips sites whose terms ban scraping.
It keeps unknown and conflicting facts visible instead of hiding them. Details: Responsible AI.

## Try it free

| What | Where |
|---|---|
| Live app, no sign-up | The demo link on this Devpost page |
| Repository | https://github.com/qing123777/founder-competitor-agent |
| Demo video | `[TEAM INPUT: YouTube or Vimeo URL]` |

The free server sleeps when nobody uses it, so the first visit can take about a minute. A run takes about
5 minutes.

## What's next

Score a larger set of real pricing cases, fix the cases where the checker says "true" or "false" when it should
say "not enough information", and test Scout with founders outside the team.
