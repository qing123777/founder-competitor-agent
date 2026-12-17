# Team review packet

What is decided, what is left before we submit, and how to check it. Submit before **2026-12-18 17:00 Paris
time**, not the later time on the Devpost banner.

Two rules for anyone filling this in:

- Write a verdict only after you have looked at the evidence yourself. A check by Claude or Codex is a
  suggestion, not a verdict.
- When a page, price, unit or quote is unclear or will not open, the answer is **cannot verify**. Never guess a
  number, and never write 0 for "no public price".

## Already decided

Decided by the owner (@qing123777) on 2026-12-15.

| Topic | Decision |
|---|---|
| Name | **Scout**, tagline "Competitor pricing, with receipts." ("Snoopy" was dropped: it is a trademarked character.) |
| Licence | MIT for our code and docs. Other packages keep their own licences; AVeriTeC stays CC BY-NC 4.0; vendor pages are not ours. |
| Public repo | Yes, after a secret scan (free tool such as `gitleaks`). Rewrite history only if it finds a real key. |
| After judging (2027-01-08) | Delete or anonymize demo data, rotate or delete the team's keys, suspend both Render services. The owner does this. |
| Reviewers | One person checks each item, not two. We say so in the submission. |
| Pricing pilot | 3 cases (below), called a "3-case pilot". The other cases are deferred: they need new runs, which cost free-tier quota and time. |
| AVeriTeC (a public fact-checking test set) | Marked as not finished on the project page, unless a real result exists by the deadline. |
| FinDER, BrowseComp-Plus and Fin-Fact | Separate component harnesses are ready; state that no system score exists unless genuine saved predictions are run. |
| Old 20-row audit | Retired with the removed knowledge base and Company directory; no review is required. See ADR 0007. |

## Still to do

| # | Task | Who | Done |
|---|---|---|---|
| 1 | Confirm the 3 pricing cases | `@Kane-JediPhilosopher` | [x] |
| 2 | Time one manual check against Scout | `[name]` | [ ] |
| 3 | Approve the submission text | `[name]` | [ ] |
| 4 | Record and upload the demo video | `[name]` | [ ] |
| 5 | Release steps (section 5) | owner | [ ] |
| 6 | Fill the Devpost page and submit | owner | [ ] |

## 1. Pricing pilot: 3 cases

Each case is a product description pasted into the live demo. The reviewer checks what Scout says about the
target competitor.

**How to check a case:**

1. Open the run. Look only at the target competitor.
2. Open every citation behind a price, an included amount, a billing period or a unit. Does the page say it?
3. Redo every unit price from the cited numbers.
4. Pick one verdict:
   - **pass**: every price is backed by its page, units are not mixed (seats, credits, minutes, conversations
     and plan fees stay apart; a yearly price is not a monthly one unless the page says so), and the maths
     is right;
   - **fail**: a price is wrong, made up, or worked out wrongly;
   - **cannot verify**: the evidence is missing or unclear.

Claude re-ran the 3 cases on the live demo on 2026-12-16 and compared each answer with the real pricing page.
In all 3, Scout did not propose the target company itself, so Claude added it by hand before confirming (any
founder can do this). Runs belong to the browser that started them, so the links below open only in the
owner's browser; anyone else re-runs the case the same way. Times are how long the run took. Claude's notes are below each case. Confirm or overrule them, then tick a verdict.

### Callin.io: price per call minute

- Description: `A voice-calling AI agent that agencies can deploy for clients, charged per call minute`
- Pricing page: <https://callin.io/pricing>
- Look for: a price per minute, and the billing behind it.
- Claude's check: suggests **pass**. Run: <https://pricing-app-4moo.onrender.com/#/runs/9e7b70ee-d5a9-4896-a49d-6d83edc369e9>, 6:53.
  - Correct: Pay as you go $0.16 per minute; Advanced $359 per month with $0.10 per minute and 3,500 minutes
    included; 60 free minutes; extra lines $10 each per month. All match the page.
  - Check: Scout files "Contact sales" under "Plan not named". The page calls it "High volume" and gives no
    price, so "no price" is right, but the plan name is missing.
  - Check: the page does not say whether the $0.10 rate is charged on top of $359. Scout does not claim
    either way.
- Verdict: [x] pass  [ ] fail  [ ] cannot verify. Reviewer / date: `@Kane-JediPhilosopher / 2026-12-16`.
  Notes: `Pricing evidence passed. The target was absent from the initial proposal and was added manually; High volume was shown without its plan name.`

### Chatfuel: monthly plan with AI credits

- Description: `A sales and support chat agent for agencies, sold as a monthly plan with AI usage credits`
- Pricing page: <https://chatfuel.com/pricing>
- Look for: the plan fee and the AI credits kept apart; credits are not money.
- Claude's check: suggests **fail**. Run: <https://pricing-app-4moo.onrender.com/#/runs/f19fc394-5108-4cb7-ba25-36c6d3986f5d>, 8:05.
  - Fixed since last time: $18 and $216/year are no longer flagged as "conflicting".
  - Matches the yearly view: Business S $18, $216/year, $20 AI credits a month; Agency S $90, $1,080/year, $100 AI credits.
    Credits are listed as included, not as a price.
  - Wrong: the page has a Monthly / Yearly toggle and opens on Yearly. Scout took the Yearly view's $18 and $90
    and labelled them "billed monthly". On Monthly the page shows **$20** and **$100** (Claude checked
    2026-12-16).
- Verdict: [ ] pass  [x] fail  [ ] cannot verify. Reviewer / date: `@Kane-JediPhilosopher / 2026-12-16`.
  Notes: `The annual-view monthly equivalents were incorrectly labelled as monthly billing. The target was absent from the initial proposal and was added manually.`

### Tidio: price per conversation

- Description: `An AI customer-support agent for small SaaS companies, billed by the conversations it resolves`
- Pricing page: <https://www.tidio.com/pricing/>
- Look for: the plan fee divided by the conversations it includes, with AI and human conversations kept apart.
- Claude's check: suggests **fail**. Run: <https://pricing-app-4moo.onrender.com/#/runs/ea063c0b-4404-486b-b1ca-e21d15f2e6cf>, 7:22.
  - Fixed since last time: Scout no longer uses the plan fee as a price per conversation.
  - Matches the annual view: Starter $33 a month, $390 a year, 50 AI + human conversations; Growth from $63 a month, $750 a
    year, 100 conversations. The page says AI and human conversations share one limit, and Scout keeps them
    together.
  - Not shown: a price per conversation ($33 ÷ 50 = $0.66). Scout compares the plans per month only. That is
    not wrong, but it does not answer "price per conversation".
  - Wrong: same toggle problem as Chatfuel. Scout labelled the Annually view's $33 and $63 "billed monthly".
    On Monthly the page shows **$39** and **$75** (Claude checked 2026-12-16).
- Verdict: [ ] pass  [x] fail  [ ] cannot verify. Reviewer / date: `@Kane-JediPhilosopher / 2026-12-16`.
  Notes: `The annual-view monthly equivalents were incorrectly labelled as monthly billing, and the requested per-conversation calculation was missing. The target was absent from the initial proposal and was added manually.`

### Result

Pass `1` · Fail `2` · Cannot verify `0` (of 3). Repeated failure: `an annual-view monthly equivalent was labelled as monthly billing`.

Competitor proposal recall for the named targets: `0/3`. All three targets were added manually at the human checkpoint before research.

A case can join the golden set (our checked answer key) only after a person confirms every claim in it. The full list of cases, the
deferred ones included, is in [`evaluation/drafts/review_packet.md`](../../evaluation/drafts/review_packet.md).

## 2. Time saved

One person checks the same 3 competitors twice, by hand and with Scout, and times both. Full steps:
[`time-saved-report.md`](time-saved-report.md).

- By hand, the result must hold, for each price: the value, plan, billing period, unit, included amount, page
  link, exact quote, and the unit-price maths.
- With Scout, count everything: waking the demo, confirming competitors, the run, opening citations, and fixing
  mistakes.

| | By hand | With Scout |
|---|---|---|
| Total time | `[ ]` | `[ ]` (of which run `[ ]`, review and fixes `[ ]`) |
| Correct prices with a source | `[ ]` | `[ ]` |
| Made-up or unsupported prices | `[ ]` | `[ ]` |
| Left unknown or conflicting | `[ ]` | `[ ]` |

Product description `[ ]` · competitors `[ ]` · date `[ ]` · person `[ ]` · demo was asleep at the start? `[ ]`

Time saved = by hand − with Scout = `[ ]` (`[ ]` %). Report it as one measured case, not a general claim, and
mention cold starts, rate limits and pages that would not open.

## 3. Submission text

Tick each box when the text matches the live app. Write the smallest correction next to it.

**Human judgment** ([`human-judgment.md`](human-judgment.md)). The split of work it describes:

- Scout reads the description, proposes competitors, collects public evidence, checks each claim, shows
  conflicts, and works out unit prices from what it recorded.
- The founder picks the market: they confirm, remove or replace up to 3 competitors before any price search.
  This is the required human checkpoint.
- The founder reads the citations, settles a conflict, leaves it in doubt, or marks it "Not a real conflict"
  (then it shows as "your call", never as verified), and alone decides their own price.
- Scout never says what the founder should charge.

- [x] The text matches the live app. Machine check on 2026-12-16: the live code does offer "Not a real
  conflict: both values are right" and labels the result "your call" rather than verified. Update the
  review-card row (2:15) of [`demo-script.md`](demo-script.md) to show this third choice explicitly.
- Reviewer / date / edits: `@Kane-JediPhilosopher / 2026-12-16 / Approved with the demo-script wording correction.`

**Responsible AI** ([`responsible-ai.md`](responsible-ai.md)). Check that it says:

- Data used: public company pages, archived copies, web search results, team-made test pages, AVeriTeC and
  FinDER (CC BY-NC 4.0), plus BrowseComp-Plus and Fin-Fact (MIT). The external datasets are separate component
  diagnostics, and fixtures are not system scores.
- Descriptions and results are stored in Postgres. A browser cookie shows each visitor their own runs. There is
  no run limit per visitor, so the text must not describe one.
- Before any web search, one short model call checks that the description is an AI agent product, and stops the
  run if it is not.
- Scrapfly is used only when a site shows a bot check, never for logins or pages `robots.txt` forbids. Its
  public pricing page, checked 2026-12-16, says the free plan gives 1,000 credits every month with no card.
- Keys live only in `.env` files or the hosting settings.
- Limits: AI agent products only; English public pages; pages can be stale, blocked or image-only; the checks
  by the evaluator agent and the NLI model (a small model that checks a quote supports a claim) can be wrong; some dates and conflicts stay open; free models can be
  down; a user may skip the citations.
- It is not financial, legal or investment advice, and must not be used to coordinate prices.

- [x] The models and providers in use are open-weight or free.
- [x] Scrapfly's terms and the demo sites' terms have been re-read. Machine check on 2026-12-16: Scrapfly puts
  responsibility for lawful and permitted use on the user. Callin, Chatfuel and Tidio each prohibit automated
  crawling or scraping in their current terms. Do not use those vendors for a final automated demo without
  permission; choose a demo vendor whose terms permit the access instead. This is a release risk, not a legal
  conclusion.
- [x] Results and limits are in, without making the 3-case pilot sound bigger than it is.
- Reviewer / date / edits: `@Kane-JediPhilosopher / 2026-12-16 / Approved after reviewing Scrapfly's monthly free allowance and target-site responsibility.`

**Devpost page** ([`project-page.md`](project-page.md)). Before publishing, every `[TEAM INPUT]` is gone and it
has: the name, the time-saved result, the pilot result, the AVeriTeC status, the public repo link and the video
link. No accuracy, speed or time claim we did not measure. Reviewer / date: `[ ]`

Machine check on 2026-12-16: not ready to approve. Safe known values are product name **Scout**, pricing pilot
**1 pass / 2 fail / 0 cannot verify**, named-target proposal recall **0/3**, and AVeriTeC **not finished**. The
time-saved result, public repository URL and video URL still require team action.

Reviewer decision: `@Kane-JediPhilosopher / 2026-12-16 / Approved the safe known values; final page remains
pending the time-saved result, public repository URL and video URL.`

## 4. Demo video

At most 3 minutes. Order: describe the product → competitor proposal → **confirm competitors** (remove or swap
one first) → live progress → prices and evidence → open one citation → a review card → a follow-up question →
closing slide. Shot list: [`demo-script.md`](demo-script.md).

Machine check on 2026-12-16: the three-minute structure is usable, but the review-card shot must explicitly
show the "Not a real conflict" choice. Recording, captions, privacy check, upload and signed-out link check are
human artifact tasks. Avoid Callin, Chatfuel and Tidio as automated live-demo sources unless permission is
obtained.

- [ ] "Scout" shows on screen.
- [ ] Both Render services were woken first; the voice-over says free services normally sleep.
- [ ] A finished run is in the history, in case a live run is slow.
- [ ] The confirm-competitors step is clear.
- [ ] One citation opens at the exact quote.
- [ ] One honest unknown or conflict is shown, and a review-card choice stays marked as the founder's call.
- [ ] The follow-up answer has citations and does not suggest a price.
- [ ] The closing slide uses only measured numbers.
- [ ] Nothing private on screen: bookmarks, notifications, keys, environment variables, database links, provider
  dashboards.
- [ ] Captions readable at 1080p.
- [ ] Uploaded to YouTube or Vimeo; the link works when signed out.
- Reviewer / date / link: `[ ]`

## 5. Release and submit

Machine check on 2026-12-16: CI for current `main` commit `a3ff807` passed in the latest recorded check, and the
product name is **Scout** in the frontend. The deployed revision cannot be proven from the repository because
the app exposes no revision identifier. The repository is still private; no root `LICENSE` or tracked secret-
scan result was found. The remaining public, signed-out, video and Devpost checks therefore stay open.

- [ ] The automatic checks (CI) on `main` pass, and the live demo shows that version.
- [ ] A non-AI description (e.g. a bakery) shows "Outside what I cover" with no search.
- [ ] The AI disclosure lists every model, provider, tool, library and plan we use.
- [ ] Secret scan of the files and Git history is clean, and old realistic-looking test pages in the history
  are checked.
- [ ] `LICENSE` (MIT) added.
- [ ] Repo is public, and the install steps work from a signed-out browser.
- [ ] Devpost project exists, teammates are invited, the repo and video links are in.
- [ ] Submitted before the deadline at the top.
- [ ] The demo stays up through judging, 2026-12-19 to 2027-01-08.

## Reply template for teammates

```text
Reviewer: @github-name, YYYY-MM-DD
Case: <name>    Verdict: pass | fail | cannot verify    Notes: <only if not a clean pass>
Text: human judgment | responsible AI | project page | demo    Verdict: approve | change: <smallest fix>
```
