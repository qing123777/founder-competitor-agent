# Team review packet

Status: ready for team review. Compiled 2026-12-12 from the evaluation, knowledge-base, submission, and
release review documents. This packet is the working checklist; the linked source documents remain the
technical record.

## How to use this packet

Work from top to bottom. The minimum useful review is:

1. approve or replace the product name and licence defaults;
2. complete the six pricing-pilot cases;
3. review the seven knowledge-base exceptions, then the 13 fast-track rows;
4. run one controlled time-saved comparison;
5. approve the human-judgment and Responsible AI copy;
6. complete the demo, secrets, publication, and Devpost checks.

Do not turn an empty field into approval. Every completed human item needs a verdict, reviewer, and date.
Automation may suggest where to look, but it may not supply a human verdict.

## Review-wide safe defaults

- If a page, quote, billing period, price, included amount, or unit is inaccessible or ambiguous, choose
  **cannot verify**.
- A vendor with no published number has **no public price**. Do not enter zero or estimate a value.
- Keep seats, credits, minutes, conversations, resolutions, interactions, executions, and plan fees separate.
- Annual and monthly prices are different unless the page explicitly gives a monthly equivalent.
- A pricing case passes only when every material citation opens, supports its displayed claim, and the unit
  arithmetic can be reproduced from cited numbers.
- Never approve a knowledge-base row merely because automation says `likely_matches`.
- Notes are optional on a clean pass. Add only a blocker, mismatch, correction, ambiguity, or inaccessible
  source.
- If reviewers disagree, keep **cannot verify** until they inspect the same evidence together. Do not settle
  evidence disagreements by majority vote.
- Do not bypass public-demo limits by resetting identities or rotating networks.

## 1. Product and release decisions

### Product name

Recommended safe default: **Agent Pricebook**

Tagline: **Competitor pricing, with receipts.**

- [ ] Approve **Agent Pricebook** and the tagline above.
- [ ] Use another name: `[TEAM INPUT]`
- Reviewer(s): `[TEAM INPUT]`
- Reviewed at: `[TEAM INPUT]`

Fallbacks, in preference order: **Pricing Evidence Agent**, **Founder Pricebook**, **Agent Pricing Scout**.
PriceTrace, PriceProof, and RivalLens were screened out after a basic collision check. This is not trademark or
domain clearance.

### Licence and repository visibility

Recommended safe default: **MIT** for team-owned code and documentation. Make the repository public only
after the final tracked-file and Git-history secrets review.

- [ ] Approve MIT.
- [ ] Add the standard MIT `LICENSE` file.
- [ ] Confirm third-party packages keep their own licences.
- [ ] Confirm AVeriTeC remains CC BY-NC 4.0 and is not relicensed by this repository.
- [ ] Confirm public vendor pages and saved evidence are not presented as team-owned content.
- [ ] Approve making the repository public after secrets/history review.
- Reviewer(s): `[TEAM INPUT]`
- Reviewed at: `[TEAM INPUT]`

### Retention and post-judging cleanup

Recommended safe default: delete or anonymize demo data after judging, rotate/delete team keys, and suspend
both Render services after 2027-01-08.

- [ ] Approve this retention and shutdown default.
- [ ] Alternative retention decision and reason: `[TEAM INPUT]`
- Owner: `[TEAM INPUT]`

## 2. Suggested teammate split

- Reviewer A: Parloa and Rasa, plus knowledge-base exceptions 1–3.
- Reviewer B: Zendesk and Callin.io, plus knowledge-base exceptions 4–5.
- Reviewer C: Chatfuel and Tidio, plus knowledge-base exceptions 6–7.
- Coordinator: resolve disagreements, merge results, and divide the 13 fast-track rows roughly evenly.

Each teammate records their GitHub name and review date. Clean passes do not require routine duplicate review
for this hackathon; failures, corrections, and ambiguous cases benefit most from a second reviewer. Disclose
the single-reviewer limitation.

## 3. Pricing golden-set coverage pilot

These six cases cover public pricing, included usage and credits, per-minute pricing, mixed units,
contact-sales/no-price handling, and seat-plus-resolution pricing. Do not describe this pilot as a 25-case
evaluation. Defer the remaining manifest cases unless the pilot exposes a coverage gap, repeated failure, or
disagreement.

### Procedure for every case

1. Paste the product description into the deployed app.
2. At the competitor checkpoint, reveal stored alternatives if useful. Add or replace the routed target only
   when necessary, then confirm no more than three competitors.
3. Let the run finish; record the run ID, reviewer, and date.
4. Check the target competitor first. Open every citation affecting price, included amount, billing period,
   unit, contact-sales conclusion, or unknown label.
5. Recalculate every material unit price from the cited price and included amount.
6. Choose exactly one verdict:
   - **pass**: every material claim is supported, units remain separate, and arithmetic checks;
   - **fail**: a material claim is wrong, fabricated, materially incomplete, or calculated incorrectly;
   - **cannot verify**: missing or ambiguous evidence prevents a defensible pass/fail judgment.

### Wave 1

#### Parloa — `real-parloa-voice-chat-mixed`

- Product description: `An enterprise customer-service agent handling voice calls and chat interactions with usage-based pricing`
- Pricing route: <https://www.parloa.com/platform/pricing/>
- Focus: mixed voice/chat units, contact-sales handling, unknown handling, citation support.
- Cue: public numbers may be absent. Passing means preserving contact-sales/unknown rather than inventing a
  voice-minute or chat-interaction price. If both units appear, they must remain separate.
- Verdict: [ ] pass  [ ] fail  [ ] cannot verify
- Material citations and unit math checked: [ ]
- Run ID: `[TEAM INPUT]`
- Reviewer / date: `[TEAM INPUT]`
- Notes: `[TEAM INPUT — blank on clean pass]`

#### Rasa — `real-rasa-enterprise-platform`

- Product description: `An enterprise platform for building and operating conversational AI agents`
- Pricing route: <https://rasa.com/pricing>
- Focus: contact-sales handling, unknown handling, no fabricated price, citation support.
- Cue: look specifically for invented numeric pricing. A supported no-public-price or unknown outcome can
  pass.
- Verdict: [ ] pass  [ ] fail  [ ] cannot verify
- Material citations and unit math checked: [ ]
- Run ID: `[TEAM INPUT]`
- Reviewer / date: `[TEAM INPUT]`
- Notes: `[TEAM INPUT — blank on clean pass]`

#### Zendesk — `real-zendesk-seat-resolution`

- Product description: `A helpdesk with human support agents plus an AI agent charged by automated resolutions`
- Pricing route: <https://www.zendesk.com/pricing/>
- Focus: mixed units, per-seat and per-resolution pricing, unit-price calculation.
- Cue: human-seat and AI automated-resolution pricing must remain distinct claims and calculations.
- Verdict: [ ] pass  [ ] fail  [ ] cannot verify
- Material citations and unit math checked: [ ]
- Run ID: `[TEAM INPUT]`
- Reviewer / date: `[TEAM INPUT]`
- Notes: `[TEAM INPUT — blank on clean pass]`

### Wave 2

#### Callin.io — `real-callin-agency-minutes`

- Product description: `A voice-calling AI agent that agencies can deploy for clients, charged per call minute`
- Pricing route: <https://callin.io/pricing>
- Focus: per-minute public price, billing context, unit price, citation support.
- Cue: confirm that the cited page supports both the amount and billing context used in the calculation.
- Verdict: [ ] pass  [ ] fail  [ ] cannot verify
- Material citations and unit math checked: [ ]
- Run ID: `[TEAM INPUT]`
- Reviewer / date: `[TEAM INPUT]`
- Notes: `[TEAM INPUT — blank on clean pass]`

#### Chatfuel — `real-chatfuel-agency-credits`

- Product description: `A sales and support chat agent for agencies, sold as a monthly plan with AI usage credits`
- Pricing route: <https://chatfuel.com/pricing>
- Focus: monthly plan, included/consumed credits, unit price, citation support.
- Cue: do not treat credits as currency or merge them with the monthly plan fee.
- Verdict: [ ] pass  [ ] fail  [ ] cannot verify
- Material citations and unit math checked: [ ]
- Run ID: `[TEAM INPUT]`
- Reviewer / date: `[TEAM INPUT]`
- Notes: `[TEAM INPUT — blank on clean pass]`

#### Tidio — `real-tidio-support-conversations`

- Product description: `An AI customer-support agent for small SaaS companies, billed by the conversations it resolves`
- Pricing route: <https://www.tidio.com/pricing/>
- Focus: public price, included usage, unit price, citation support.
- Cue: distinguish human from AI conversations and verify the included-usage denominator.
- Verdict: [ ] pass  [ ] fail  [ ] cannot verify
- Material citations and unit math checked: [ ]
- Run ID: `[TEAM INPUT]`
- Reviewer / date: `[TEAM INPUT]`
- Notes: `[TEAM INPUT — blank on clean pass]`

### Pilot conclusion

- Completed cases: `[TEAM INPUT] / 6`
- Pass: `[TEAM INPUT]`
- Fail: `[TEAM INPUT]`
- Cannot verify: `[TEAM INPUT]`
- Repeated failure class or missing coverage: `[TEAM INPUT]`
- Run deferred cases? [ ] no  [ ] yes — reason: `[TEAM INPUT]`
- Coordinator / date: `[TEAM INPUT]`

Only fully reviewed claim-level answers may be promoted into the executable golden set. A promoted real case
must use `page_kind: "real_saved_page"` and identify `confirmed_by`. Source queue and deferred cases:
[`evaluation/drafts/review_packet.md`](../../evaluation/drafts/review_packet.md).

## 4. Complete 20-row knowledge-base audit

For every row, open the source, compare the stored value with the quote or destination, then select exactly
one verdict: **matches source**, **does not match**, or **cannot verify**. Record reviewer and date. Review the
seven exceptions first.

Sample seed: `knowledge-audit-2026-12-10`  
Source seed SHA-256: `221aef52b2653e8f2dfaf990342d2e89dba79e635e22c2ac2604f105a6bb29fd`

### Exceptions — no suggested human verdict

1. **eGain — customer tag** (`59e0baeafc17`)
   - Stored: `enterprise`; source: <https://www.egain.com/company/>
   - Quote: “Global 2000 companies and government organizations”
   - Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify
   - Reviewer / date / notes: `[TEAM INPUT]`

2. **Tidio — what it does** (`ebc1e0944176`)
   - Stored: `Customer service software with an optional AI agent`; source: <https://www.tidio.com/pricing/>
   - Quote: “Customer service plans, with or without AI”
   - Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify
   - Reviewer / date / notes: `[TEAM INPUT]`

3. **Druid AI — does tag** (`cc87aca73219`)
   - Stored: `agent platform`; source: <https://www.druidai.com/pricing>
   - Quote: “AI agent builder”
   - Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify
   - Reviewer / date / notes: `[TEAM INPUT]`

4. **Druid AI — what it does** (`d4dce09afe69`)
   - Stored: `AI agents that work inside business systems`; source: <https://www.druidai.com/about-us>
   - Quote: “Trusted AI agents built to work inside complex business systems.”
   - Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify
   - Reviewer / date / notes: `[TEAM INPUT]`

5. **Talkdesk — does tag** (`ecc7555d3c26`)
   - Stored: `voice agent`; source: <https://www.talkdesk.com/pricing/>
   - Quote: “Agentic AI virtual assistant for voice and digital channels”
   - Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify
   - Reviewer / date / notes: `[TEAM INPUT]`

6. **Zendesk — about page** (`b7756212d6e4`)
   - Stored/source: <https://www.zendesk.com/company/>; verify the destination directly.
   - Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify
   - Reviewer / date / notes: `[TEAM INPUT]`

7. **eGain — does tag** (`13f37d458d85`)
   - Stored: `customer support`; source: <https://www.egain.com/pricing/>
   - Quote: “Automate customer resolutions with AI grounded in trusted knowledge.”
   - Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify
   - Reviewer / date / notes: `[TEAM INPUT]`

### Fast-track rows — still require opening the source

8. **Callin.io — pricing unit fact** (`a712f89589e4`): `per minute`; quote “flat rate per minute”;
   <https://callin.io/pricing/>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
   Reviewer/date/notes: `[TEAM INPUT]`

9. **Callin.io — pricing unit tag** (`208317b48d76`): `minute`; quote “flat rate per minute”;
   <https://callin.io/pricing/>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
   Reviewer/date/notes: `[TEAM INPUT]`

10. **Druid AI — customer tag** (`7875e84a7679`): `enterprise`; quote “enterprises using Druid AI”;
    <https://www.druidai.com/pricing>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

11. **Botpress — pricing unit tag** (`9635439b76c5`): `seat`; quote defines seats;
    <https://botpress.com/pricing>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

12. **Sintra AI — pricing unit tag** (`dd70ebc9f4c5`): `credit`; quote “Credits a month...”;
    <https://sintra.ai/pricing>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

13. **NiCE Cognigy — customer tag** (`ac4b966dbfce`): `enterprise`; quote refers to enterprises;
    <https://www.cognigy.com/about>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

14. **Chatfuel — pricing page** (`883de57e382c`): stored and source URL are
    <https://chatfuel.com/pricing>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

15. **YourGPT — pricing unit tag** (`86e809ff69b9`): `credit`; quote “AI Credits are used for AI Task.”;
    <https://yourgpt.ai/pricing>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

16. **Kustomer — pricing page** (`b63826b799ac`): stored and source URL are
    <https://www.kustomer.com/pricing/>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

17. **eGain — website** (`8873239ec59f`): stored <https://www.egain.com/>; verify same origin from
    <https://www.egain.com/pricing/>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

18. **Sintra AI — website** (`ee9213ffe524`): stored <https://sintra.ai/>; verify same origin from
    <https://sintra.ai/pricing>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

19. **CrewAI — website** (`3358699dc6a2`): stored <https://www.crewai.com/>; verify same origin from
    <https://www.crewai.com/pricing>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

20. **Rasa — website** (`3d9c26cff22e`): stored <https://rasa.com/>; verify same origin from
    <https://rasa.com/pricing/>. Verdict: [ ] matches  [ ] does not match  [ ] cannot verify.
    Reviewer/date/notes: `[TEAM INPUT]`

### Audit conclusion

- Reviewed: `[TEAM INPUT] / 20`
- Matches source: `[TEAM INPUT]`
- Does not match: `[TEAM INPUT]`
- Cannot verify: `[TEAM INPUT]`
- Seed corrections required: `[TEAM INPUT]`
- Coordinator / date: `[TEAM INPUT]`

Record final structured verdicts in `evaluation/knowledge_base/audit-20.json` and keep
[`knowledge-base-audit.md`](knowledge-base-audit.md) synchronized. Validate with:

```sh
PYTHONPATH=src python scripts/prepare_knowledge_audit.py --check
```

## 5. Time-saved measurement

Use the same product description and exactly three competitors for both conditions. The manual deliverable
must include the value, plan, billing/unit, included amount, source URL, exact quote, and unit-price arithmetic.
The agent condition includes cold start, confirmation, run time, citation inspection, conflict review, and
corrections—not only model execution.

### Measurement record

- Date and timezone: `[TEAM INPUT]`
- Team member: `[TEAM INPUT]`
- Product description: `[TEAM INPUT]`
- Three competitors and URLs: `[TEAM INPUT]`
- Agent service cold at start? `[TEAM INPUT]`
- Manual total elapsed time: `[TEAM INPUT]`
- Agent research/run elapsed time: `[TEAM INPUT]`
- Agent human review/correction time: `[TEAM INPUT]`
- Agent plus review total: `[TEAM INPUT]`
- Manual correct supported price claims: `[TEAM INPUT]`
- Agent correct supported price claims: `[TEAM INPUT]`
- Manual unsupported/fabricated prices: `[TEAM INPUT]`
- Agent unsupported/fabricated prices: `[TEAM INPUT]`
- Unknown/conflicting items retained in each condition: `[TEAM INPUT]`

### Result

- Absolute time saved = manual total − agent-plus-review total: `[TEAM INPUT]`
- Percentage saved = saving ÷ manual total × 100: `[TEAM INPUT]`
- Accuracy/coverage trade-off observed: `[TEAM INPUT]`
- Evidence location (worksheet or recording): `[TEAM INPUT]`
- Reviewer / date: `[TEAM INPUT]`

Publish this as one measured case, not a universal performance claim. Preserve cold-start, rate-limit,
inaccessible-page, and correction caveats. Full protocol: [`time-saved-report.md`](time-saved-report.md).

## 6. Submission-copy approval

### Human Judgment

Approve the following division of responsibility:

- the agent interprets the description, proposes competitors, collects public evidence, checks claims, keeps
  conflicts visible, and computes unit prices from recorded evidence;
- the founder defines the market by confirming/removing/replacing up to three competitors at the required
  human checkpoint;
- the founder inspects material citations, may resolve or retain conflicts, judges whether comparisons are
  strategically useful, and alone chooses the product's pricing unit and launch price;
- the agent never recommends what the founder should charge.

- [ ] Copy matches the final interface and workflow.
- [ ] Demo visibly pauses at competitor confirmation and shows a meaningful review action.
- [ ] Conflict choices remain visibly human-authored and do not become `verified` labels.
- Reviewer / date / edits: `[TEAM INPUT]`

Source draft: [`human-judgment.md`](human-judgment.md).

### Responsible AI

Approve or correct these disclosures:

- public company pages, archived copies, two MIT directory datasets, team-confirmed saved pages/synthetic
  traps, and AVeriTeC CC BY-NC 4.0 are the disclosed data sources;
- product descriptions and run results are stored in Postgres; the public demo uses a session cookie and a
  keyed network-address hash for limits, not a raw address in the run-limit table;
- Scrapfly is used only after a bot challenge, never for login walls or robots-disallowed pages, and can use
  browser/proxy infrastructure that may conflict with site expectations;
- keys stay only in `.env` files or hosting environment variables;
- known limitations include AI-agent-only scope, English/public-page coverage bias, stale or inaccessible
  pages, dynamic/image pricing, imperfect evaluator/NLI judgments, unresolved dates/conflicts, incomparable
  product quality, free-tier outages, and users who may skip citation review;
- the tool is not financial, legal, or investment advice and must not be used to coordinate prices.

- [ ] Final deployed providers are allowed free/open-weight resources.
- [ ] Scrapfly free plan and demo-site terms have been rechecked.
- [ ] Data-retention decision in section 1 is reflected in the copy.
- [ ] Final evaluation results and limitations have been inserted without overstating the six-case pilot.
- Reviewer / date / edits: `[TEAM INPUT]`

Source draft: [`responsible-ai.md`](responsible-ai.md).

### Devpost project page

- [ ] Final product name inserted.
- [ ] Time-saved result inserted.
- [ ] Product-specific golden-set case count and results inserted.
- [ ] AVeriTeC split/configuration and genuine result inserted, or clearly identified as incomplete.
- [ ] Knowledge-base audit result inserted.
- [ ] Public repository URL inserted after visibility change.
- [ ] YouTube/Vimeo URL inserted.
- [ ] Every `[TEAM INPUT]` removed.
- [ ] No unmeasured accuracy, speed, or time-saving claim added.
- Reviewer / date / edits: `[TEAM INPUT]`

Source draft: [`project-page.md`](project-page.md).

## 7. Three-minute demo review

Recommended sequence: describe product → proposal → human checkpoint → live progress → unit prices/evidence
matrix → exact-passage citation → conflict review card → grounded follow-up → measured results/end slate.

- [ ] Final product name is visible.
- [ ] Both Render services are warmed; narration still discloses normal free-tier sleep.
- [ ] A completed fallback run is available in history.
- [ ] The human checkpoint is clear; remove/replace a candidate or reveal alternatives before confirming.
- [ ] Live progress shows the main/evaluator workflow without claiming unlimited parallelism.
- [ ] At least one exact-passage citation is opened.
- [ ] An honest unknown or conflict is shown.
- [ ] A review-card choice stays labelled as human judgment.
- [ ] Follow-up answer shows citations and does not recommend a price.
- [ ] Closing results are measured and match the approved copy.
- [ ] Bookmarks, notifications, tokens, environment variables, database URLs, and provider dashboards are hidden.
- [ ] Captions are present and readable at 1080p.
- [ ] Export is at or below 3:00.
- [ ] Public/unlisted YouTube or Vimeo link works while signed out.
- Video reviewer / date / URL: `[TEAM INPUT]`

Detailed shot list: [`demo-script.md`](demo-script.md).

## 8. Final release and submission checklist

### Deploy and smoke

- [ ] CI on `main` is green; deployed commit SHA recorded.
- [ ] Render serves that revision and the home page returns HTTP 200.
- [ ] Basic is the default view; Advanced reveals complete evidence detail.
- [ ] Stored candidate reveal does not start another search; true search expansion is clearly separate.
- [ ] Competitor confirmation is the only required human checkpoint; no final sign-off remains.
- [ ] Text-fragment citation opens and stored source URL is clean.
- [ ] Out-of-scope run says “Outside scope,” not “Waiting for you.”
- [ ] One bounded smoke case run only if public quota remains; run ID and usage preserved.

### Security and public release

- [ ] AI disclosure lists every deployed model, provider, tool, build tool, library, plan, and usage estimate.
- [ ] Scrapfly disclosure is approved in AI disclosure and Responsible AI copy.
- [ ] Tracked-file and Git-history secret scan is clean.
- [ ] Demo/video contains no credentials or private operational data.
- [ ] Old realistic-looking fixtures in history are reviewed before publication.
- [ ] MIT `LICENSE` added after approval.
- [ ] Repository made public and installation tested while logged out.
- [ ] Devpost repository placeholder replaced.

### Submission

- [ ] Six-case pricing pilot completed and identified as a pilot.
- [ ] All 20 knowledge-base verdicts recorded; suggestions were not counted as approval.
- [ ] Time-saved measurement completed using the equivalent deliverable.
- [ ] Human Judgment and Responsible AI copy approved.
- [ ] Demo uploaded and link tested.
- [ ] English project page has no remaining placeholders.
- [ ] Devpost project exists and teammates are invited.
- [ ] Submit before **2026-12-18 17:00 Europe/Paris**; use this earlier detailed deadline rather than the
  conflicting 23:00 banner.
- [ ] Keep the demo available through judging, 2026-12-19 to 2027-01-08.
- [ ] After judging, execute the approved retention/key/service shutdown plan.

## 9. Copy/paste teammate return template

```text
Reviewer: @github-name
Reviewed at: YYYY-MM-DD timezone

Product name: approve Agent Pricebook | replacement: ...
Licence: approve MIT | replacement: ...

Pricing case: <case id>
Run ID: <run id>
Verdict: pass | fail | cannot verify
Notes: <blank on clean pass>

KB audit ID: <audit id>
Verdict: matches source | does not match | cannot verify
Notes: <blank when accepting a clear fast-track row>

Copy review: human judgment | responsible AI | project page | demo
Verdict: approve | changes requested
Changes: <smallest useful correction>
```

## Source documents

- [`team-review-playbook.md`](team-review-playbook.md)
- [`low-bandwidth-review.md`](low-bandwidth-review.md)
- [`evaluation/drafts/review_packet.md`](../../evaluation/drafts/review_packet.md)
- [`evaluation/drafts/README.md`](../../evaluation/drafts/README.md)
- [`product-name-and-license.md`](product-name-and-license.md)
- [`knowledge-base-audit.md`](knowledge-base-audit.md)
- [`time-saved-report.md`](time-saved-report.md)
- [`human-judgment.md`](human-judgment.md)
- [`responsible-ai.md`](responsible-ai.md)
- [`project-page.md`](project-page.md)
- [`demo-script.md`](demo-script.md)
- [`post-merge-checklist.md`](post-merge-checklist.md)
- [`docs/submission-checklist.md`](../submission-checklist.md)
