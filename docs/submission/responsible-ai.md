# Responsible AI

## Data

| Data | Where it comes from | Personal data? |
|---|---|---|
| Competitors' pricing pages | Public websites, and public Wayback Machine copies when a page can't be read | No |
| Competitor candidates | Web search results | No |
| The founder's product description and run results | Typed by the founder, stored in Postgres for their run history | Not asked for; we ask users not to enter any |
| Evaluation data | Public benchmarks (Fin-Fact, AVeriTeC, FinDER, BrowseComp-Plus) and our own saved pages and synthetic test traps | No |

## Privacy and security

- Each visitor sees only their own runs, through a browser cookie. The demo does not store visitors' network
  addresses.
- API keys live only in the server's environment, never in the repository, the video or screenshots.
- Before any web search, one short model call checks the description is about an AI-agent product. If not (for
  example, a bakery), the run stops with no search.

## Respecting websites

| Rule | How |
|---|---|
| Public pages only | Scout never logs in or gets past a login wall |
| `robots.txt` | Followed; a page it disallows is not read |
| Sites whose terms ban scraping | Blocked before any request, from a list the team reviews (callin.io, chatfuel.com, tidio.com, checked 2026-12-17; intercom.com, voiceflow.com, lindy.ai, sitegpt.ai, crisp.chat, checked 2026-12-18). The competitor stays visible with its link and the reason |
| Bot checks | Only then does Scout retry once through Scrapfly's free tier. This can get past a bot check, so we disclose it here. If it still fails, the price stays "unknown" |
| Volume | A run reads a small, capped number of pages |

## Known limitations and failure cases

| Limitation | What the founder sees |
|---|---|
| Prices in images, calculators or behind "Request a demo" | The fact is "unknown", or shown as "Contact sales" |
| Official pages that disagree | Both values, labelled "conflicting"; the founder chooses or leaves it in doubt |
| An old price replaced by a newer one | The old value labelled "outdated" |
| A saved page can be older than the live one | Each citation opens the saved copy and also links to the live page |
| Competitor tags are the model's guess | The founder checks them at the checkpoint |
| Free-tier limits, sleeping servers, provider outages | A slower run, or more "unknown" facts |
| The checker is imperfect | Some facts may be labelled wrong; every one links to its source so the founder can check |
| Users may not open citations | Scout can't force careful review; the demo shows how |

## Bias

Scout works best on companies with public, English, text-based pricing pages. Regional, private or sales-led
companies are covered less well. A company's own page proves its list price, not its marketing claims, so those
are labelled "company-claimed".

## How we test it, honestly

| Test | Result | Note |
|---|---|---|
| Fin-Fact, 52 cases (2026-12-17): 45 claims with evidence + 7 with none. Fixes were tuned on separate practice cases, then each version run once on these | **Before:** 22 of 45 right (49%), 8 of 15 "not enough information" cases answered true or false. **With our fix** (a true/false answer must quote the sentence that settles it): 21 of 45 (47%), only 3 such overclaims. **Best tuned version:** 23 of 45 (51%), but 10 overclaims. All versions declined 7 of 7 cases with no usable evidence | A small check of the fact-checking step only, not an official Fin-Fact score. We keep the quote-check version: a wrong "true" misleads a founder more than an honest "not enough information". Details: `docs/evaluation-findings/finfact.md` |
| Six synthetic traps (made-up quote, unsupported quote, image-only price, conflicting pages, old price, marketing claim) | All six scored as expected | Recorded answers that check the scoring rules, not a live model run |

These are small diagnostics. We don't combine them into one score. With one free model, accuracy stayed
around 50%; we did not reach our 60% target.

## Boundaries

Scout is not financial, legal or investment advice. It must not be used to coordinate prices, scrape private
accounts or profile individuals. It shows the market; the price is the founder's decision.
