# Time-Saved Report

## The test

A founder is building "an AI meeting notes tool for small teams" and wants to know what three competitors
charge: Otter.ai, Fireflies.ai and tl;dv. That means 14 prices, each with its billing, its unit and a link to
where it comes from, all in one table. We compared three ways of getting there.

## How long each way takes

| Step | By hand | By hand + Google AI (Gemini) | With Scout |
|---|---|---|---|
| Start | Think of keywords: 1 min | Ask one question: 2 min | Describe the product in one sentence: 0.5 min |
| Find the competitors | Search and open their pricing pages: 15 min | Read the AI's answer: 3 min | Scout finds them: 0.7 min |
| Choose | – | – | Confirm the three competitors: 1 min |
| Get each price right | Read every page, drop old or wrong prices: 35 min | Check every price the AI gave on the real page: 25 min | Scout reads and double-checks every price: 4.6 min |
| Make the table | Done while sorting | Copy prices into a table: 12 min | Built in, one click to copy |
| Review and sum up | Write a summary: 8 min | Fix the AI's summary: 5 min | Check the sources and the 3 "unknown" prices: 8 min |
| **Total** | **about 60 min** | **about 45 min** | **about 15 min** |

Scout's own work took 5 minutes 17 seconds on this test, and 4 minutes 16 seconds on the run in our demo video
(three AI customer support products, 35 facts checked). The founder doesn't need to watch while it runs.

## Why the AI search still takes 45 minutes

Gemini finds prices fast, but you can't trust them without checking. Studies of AI search found many answers
wrong or not backed by the page they link to [1][2]. So the founder still opens every page and checks every
price, and that is the slow part. Scout does that checking with a second agent, and each price links to the
exact sentence on the competitor's page, which makes checking about twice as fast [3].

Some companies hide prices behind "Request a demo": between a quarter and two thirds of software companies do
this [4][5]. By hand, that means filling in a form and waiting, often a day or more [6]. Scout just notes
"Contact sales" and moves on. We left that waiting out of the times above.

## What it costs

| | By hand | By hand + Google AI | Scout |
|---|---|---|---|
| Money | $0 | $0 | $0 |
| Founder's time | 60 min | 45 min | 15 min |

Scout only uses free services: open-weight AI models on free plans, free search, free hosting. Its only limit
is the daily free quota.

## Conclusion

| Compared with | Time saved |
|---|---|
| Doing it by hand | **about 45 minutes, three quarters of the time** |
| Using Google's AI search | **about 30 minutes, two thirds of the time** |

Scout turns an hour of searching and checking into about 15 minutes, and most of those 15 minutes go to
reviewing a table that is already checked. It saves less when the founder swaps many competitors or when a
site blocks automated reading. It saves more when competitors hide their prices.

*The "by hand" and "Google AI" times, and Scout's review time, are estimates from published studies [7]. Scout's 8
minutes of review is the quick end of the range: about half a minute per price when each one links to its exact
sentence. Before
the final version, a teammate will time them once on the same three competitors.*

## Sources

1. Columbia Journalism Review, Tow Center (2025). *AI Search Has A Citation Problem.* https://www.cjr.org/tow_center/we-compared-eight-ai-search-engines-theyre-all-bad-at-citing-news.php
2. Oumi analysis of Google AI Overviews, reported by TechRepublic (2026). https://www.techrepublic.com/article/google-ai-overviews-inaccurate-answers-analysis/
3. Slobodkin et al. (2024). *Attribute First, then Generate.* https://arxiv.org/abs/2403.17104
4. The Front Desk Review (2026). *SaaS pricing transparency.* https://frontdeskreview.com/insights/saas-pricing-transparency/
5. Wynter (2026). *B2B SaaS pricing study.* https://wynter.com/research/b2b-saas-pricing-study
6. Oldroyd, McElheran and Elkington (2011). *The Short Life of Online Sales Leads.* Harvard Business Review. https://hbr.org/2011/03/the-short-life-of-online-sales-leads
7. Time per step: Spatharioti et al. (2023), https://arxiv.org/abs/2307.03744, and Si et al. (2024), https://arxiv.org/abs/2310.12558
