# Time-Saved Report

Draft, 2026-12-17. Times marked *est.* are estimates from published studies; they still need one timed check by
a team member before the final PDF. Times marked *measured* come from our own run on the live demo.

## 1. Test scenario

All three methods do the same job, on the same test case.

| Item | Value |
|---|---|
| Founder's product | "An AI meeting notes tool for small teams" |
| Competitors | Otter.ai, Fireflies.ai, tl;dv (the three Scout proposed and the founder confirmed) |
| Deliverable | One table: every plan's price, billing (monthly/yearly), unit (per user/seat), source link; plus a short summary |
| Size of the job | 3 competitors, 14 prices, 22 facts in total (plans, prices, included usage) |
| Scout run | `dafaa6ae-f4ae-4d91-aafe-b97df8d755cc`, live demo, 2026-12-16 |

The three methods:

| Method | How the founder works |
|---|---|
| A. Manual | Search engine plus the competitors' own websites |
| B. Manual + AI search | Starts from Google's AI answer (Gemini in AI Mode / AI Overviews), then checks it |
| C. Scout | Describes the product, confirms the competitors, reviews Scout's checked table |

## 2. Step-by-step comparison

| Step | A. Manual | B. Manual + AI search | C. Scout |
|---|---|---|---|
| 1. Start | Think of keywords: **0.5–1 min** | Type one question: **1–2 min** | Type one sentence: **0.5 min** |
| 2. Find competitors and their pricing pages | Search, skip ads and listicles, open 3 pricing pages (about 4 lookups × 3.4 min [1]): **~15 min** *est.* | Wait for and read the AI answer; note names and prices (1.6 min per lookup with LLM search [1]): **2–3 min** *est.* | Scout searches, checks each link, ranks candidates: **0.7 min** *measured* (founder waits) |
| 3. Human checkpoint | n/a | n/a | Founder confirms or swaps competitors: **~1 min** |
| 4. Get the prices right | Read each page, drop noise (old posts, reseller prices), keep current prices: 14 prices × ~2.5 min [2]: **~35 min** *est.* (includes step 5) | Open each cited page and find the price: 14 prices × 1.5–2 min [2]: **21–28 min** *est.* | Two agents read and check every fact: **4.6 min** *measured* (founder can leave) |
| 5. Put it in a table | Done while sorting in step 4 | Copy checked prices into a table, align monthly/yearly and per-seat: **10–15 min** *est.* | Built in ("At a glance"); "Copy table": **<1 min** |
| 6. Review | Done while sorting in step 4 | Done in step 4 | Read the table, open one source per competitor plus the 3 prices marked unknown (each link opens the exact quote [3]): **10–15 min** *est.* |
| 7. Summarise | Write it: **~8 min** *est.* | Ask the AI, then fix it to match the table: **~5 min** *est.* | Read the summary figures: **~1 min** |
| **Total time** | **~60 min** | **~40–55 min (mid: 45)** | **~18–24 min (mid: 20)** |
| Founder's hands-on time | ~60 min | ~40–55 min | ~13–19 min (Scout works alone for ~5 min) |

Numbers in brackets point to the references at the end. The manual total of about 60 minutes is our team's own estimate, and
it matches the published per-step times above.

## 3. Measured Scout runs

| Run | Competitors | Find competitors | Check prices | Whole run | Model calls | Facts |
|---|---|---|---|---|---|---|
| AI meeting notes for small teams (this report's test case) | Otter.ai, Fireflies.ai, tl;dv | 0:42 | 4:35 | **5:17** | 53 | 22 |
| AI receptionist for small clinics | First Ring, Voxvalley, DrMate | n/a | n/a | **5:08** | n/a | 19 |
| AI meeting notes (earlier build) | Otter.ai, Fellow, MeetGeek | n/a | n/a | **7:09** | n/a | 29 |

If the free server is asleep, add about 1 minute for it to wake.

## 4. Why AI search still takes long

| Finding | Number | Source |
|---|---|---|
| LLM search halves the time to find a fact | 3.4 → 1.6 min per lookup | Spatharioti et al., 2023 [1] |
| AI search tools often get cited facts wrong | >60% of answers wrong across 8 tools; Gemini fully correct once | Columbia Journalism Review, 2025 [4] |
| Correct AI Overview answers are often not backed by their links | 91% accurate, but 56% of correct answers ungrounded | Oumi analysis, 2026 [5] |
| AI Overview claims unsupported or contradicted by their citations | about 11% (upper bound) | WashU audit, 2026 [6] |
| Time to check the citations of one AI search answer | about 4 min | Liu et al., 2023 [7] |

So with AI search the founder saves time finding prices (step 2), but still checks each one by hand (step 4).
Scout does that check with a second agent and links each price to the exact quote, which roughly halves the
founder's checking time [3].

## 5. "Request a demo": the hidden cost

| Finding | Number | Source |
|---|---|---|
| Business tools that publish no price at all | 24.5% of 2,055 tools | The Front Desk Review, 2026 [8] |
| B2B SaaS leaders who say they hide pricing | 62% of 50 surveyed | Wynter, 2026 [9] |
| Average wait for a reply to a web lead (companies replying within 30 days) | 42 hours | Oldroyd et al., HBR 2011 [10] |

| Method | What happens on a "Request a demo" page |
|---|---|
| A. Manual / B. AI search | Fill the form and wait hours or days, or give up on that competitor |
| C. Scout | Records "Contact sales" with its source and moves on |

The totals in section 2 leave this wait out, so the manual times are on the low side.

## 6. What it costs

| | A. Manual | B. Manual + AI search | C. Scout |
|---|---|---|---|
| Money per report | $0 | $0 (free AI search) | **$0** |
| Founder time per report | ~60 min | ~45 min | ~20 min |
| Limit | Founder's time | Founder's time | Free quotas (e.g. OpenRouter free models: 50 requests/day; Tavily: 1,000 searches/month) |

Scout runs only on free services with no credit card (`RULES.md`, `docs/ai-disclosure.md`):

| Need | Service (free tier) |
|---|---|
| Models | Open-weight models: NVIDIA API catalog, Groq, OpenRouter `:free` |
| Web search | Tavily free tier, then Hermes keyless search |
| Page checks | Our own open-weight NLI model |
| Database / hosting | Neon free Postgres / Render free web services |

Usage of this report's test run: 53 model calls, 161k tokens, 81 tool calls, $0.

## 7. Conclusion

| Compared with | Time saved | Share of time saved |
|---|---|---|
| A. Manual (~60 min) | **~40 min** (range 36–42) | **about two thirds** (60–70%) |
| B. Manual + AI search (~45 min) | **~25 min** (range 16–37) | **about half** (40–67%) |

For three competitors, Scout turns an hour of searching and checking into about 20 minutes, most of it spent
reviewing a table that is already checked. Even against a founder who already uses Google's AI search, it saves
about 25 minutes, because the slow part was never finding prices, it was checking them. Scout does that
checking with a second agent and points every price to its exact quote, so the founder only reviews. And it
costs nothing to run.

These are ranges, not promises:

| Scout saves less when… | Scout saves more when… |
|---|---|
| The founder swaps many competitors (each swap means another search) | Competitors hide prices behind "Request a demo" (the manual wait can take days) |
| Pricing pages block automated reading (those prices stay "unknown" and are checked by hand) | The founder compares more than once, e.g. every quarter |
| Free model quotas slow the run | |

## 8. Before the final PDF

| To do | Who |
|---|---|
| Time method A once on the same three competitors, step by step, and replace the *est.* values | Team member |
| Time method B the same way (Google AI Mode), and replace the *est.* values | Team member |
| Time Scout's review step on one real run | Team member |
| Keep the stopwatch notes or a screen recording as evidence | Team member |

## References

1. Spatharioti, S. E. et al. (2023). *Comparing Traditional and LLM-based Search for Consumer Choice.* https://arxiv.org/abs/2307.03744
2. Si, C. et al. (2024). *Large Language Models Help Humans Verify Truthfulness, Except When They Are Convincingly Wrong.* 2.53 min to check one claim against a retrieved passage. https://arxiv.org/abs/2310.12558
3. Slobodkin, A. et al. (2024). *Attribute First, then Generate.* Exact-passage citations took about half the checking time. https://arxiv.org/abs/2403.17104
4. Jaźwińska, K. and Chandrasekar, A. (2025). *AI Search Has A Citation Problem.* Columbia Journalism Review, Tow Center. https://www.cjr.org/tow_center/we-compared-eight-ai-search-engines-theyre-all-bad-at-citing-news.php
5. Oumi analysis of Google AI Overviews, reported by TechRepublic (2026). https://www.techrepublic.com/article/google-ai-overviews-inaccurate-answers-analysis/
6. Washington University in St. Louis (2026). *WashU research finds gaps in Google AI Overview citations.* https://source.washu.edu/2026/09/washu-research-finds-gaps-in-google-ai-overview-citations-claims/
7. Liu, N. F., Zhang, T. and Liang, P. (2023). *Evaluating Verifiability in Generative Search Engines.* https://arxiv.org/abs/2304.09848
8. The Front Desk Review (2026). *SaaS pricing transparency.* https://frontdeskreview.com/insights/saas-pricing-transparency/
9. Wynter (2026). *B2B SaaS pricing study.* https://wynter.com/research/b2b-saas-pricing-study
10. Oldroyd, J. B., McElheran, K. and Elkington, D. (2011). *The Short Life of Online Sales Leads.* Harvard Business Review 89(3). https://hbr.org/2011/03/the-short-life-of-online-sales-leads
