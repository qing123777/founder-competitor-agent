# Responsible AI

Status: submission-ready draft. Add final evaluation results and recheck the deployed configuration before
publishing.

## Data used

- Public competitor websites and public archived copies, fetched for the founder's requested investigation.
- Web search results, used only to find competitor candidates; a candidate is kept only if search returned
  its site.
- Team-confirmed saved pages and synthetic traps for product evaluation.
- AVeriTeC under CC BY-NC 4.0 for an external claim-verification benchmark. Its leakage-resistant adapter and
  deterministic development subset are implemented, but no system result exists until a genuine four-way
  verifier is implemented and run with the pinned frozen corpus (`docs/averitec.md`).
- FinDER under CC BY-NC 4.0 for financial retrieval and grounded-answer diagnostics; BrowseComp-Plus under
  MIT for fixed-corpus search and citation diagnostics; and Fin-Fact under MIT for evidence-conditioned
  verification and abstention diagnostics. Their adapters and deterministic subsets are implemented, but
  checked-in fixtures are harness tests and no system score exists yet (`docs/evaluation.md`).

The application is not designed to collect personal or sensitive information. A founder's product description
and run results are stored in Postgres for run history. The public demo uses a browser cookie so each visitor
sees only their own runs. It does not limit how many runs a visitor starts, and it does not store visitors'
network addresses. The team must delete or anonymize demo data after judging according to its retention plan.

## Source access and Scrapfly

The system first uses an ordinary HTTP request and follows `robots.txt`. If a public pricing page presents a
bot challenge, it may retry through Scrapfly's anti-bot service. Scrapfly can use browser automation and proxy
infrastructure to get past bot checks, which may conflict with a site's terms or expectations even when the
page is public. The system therefore:

- uses Scrapfly only after a bot-check response, not as the default fetcher;
- never logs in or bypasses an authentication wall;
- never uses it when `robots.txt` disallows access;
- checks an explicit, human-reviewed site-terms registry before any fetch, scraping-provider retry or archive
  fallback, and keeps a restricted product visible only as a blocked manual-review link;
- makes at most the run's bounded number of page requests;
- records Scrapfly usage with the run; and
- leaves the claim unknown when access still fails or the free quota is exhausted.

Before submission, the team must recheck Scrapfly's free plan and the terms of sites shown in the demo.

## Privacy and security

- API keys exist only in local `.env` files or hosting environment variables and must not appear in the
  repository, Devpost page, screenshots, logs, or video.
- Saved pages can contain unrelated public text. The interface exposes only pages collected for that visitor's
  run, and the team should not enter personal data in product descriptions.
- Citations point to a saved copy for reproducibility and provide a separate link to the live source.
- Before any web search, one short model call checks that the description is about an AI agent product. If it
  is not (for example, a bakery), the run stops and no search is made (`docs/adr/0010-scope-gate-before-search.md`).
- The demo has no per-visitor run limit during judging, so judges are never turned away. The cost is that heavy
  use can run out the shared free model quota for a while.

## Known limitations and failure cases

- **Scope:** prompts are built for founders of AI-agent products, not arbitrary businesses.
- **Competitor tags:** what each candidate does, its customer type and pricing unit are the model's unchecked
  reading of search results. Before confirmation, code only checks whether candidate links answer and may run
  one bounded discovery expansion; it keeps failures visible with their reason and link. The founder confirms
  the list before any price facts are extracted or evaluated.
- **Coverage bias:** companies with English, public, text-readable pricing pages are easier to evaluate than
  regional, private, image-heavy, or sales-led businesses.
- **Source bias:** a company page is authoritative for its own list price, but not independent proof of
  marketing claims or product quality.
- **Freshness:** a saved page proves what the system read, not that the live page has not changed since.
- **Extraction:** JavaScript-rendered cards, images, calculators, regional pricing, taxes, and annual discounts
  can be missed or misread.
- **Verification:** NLI support scores and evaluator-agent judgments are imperfect. A supported sentence can
  still omit decisive context.
- **Conflict handling:** publication dates can be missing or misleading; unresolved official disagreement is
  shown to the founder rather than silently settled.
- **Unit-price comparability:** equal units do not guarantee equal service quality, features, or customer value.
- **Free-tier reliability:** rate limits, sleeping services, and provider outages can slow a run or leave facts
  unknown. Fallbacks improve availability but may change model behavior.
- **Human behavior:** users may not open citations. The demo explicitly shows citation inspection, but the
  system cannot guarantee careful review.

## Bias mitigations

- Preserve unknown and conflicting outcomes instead of rewarding a complete-looking answer.
- Keep marketing claims distinct as `company-claimed` unless independent evidence settles them.
- Compare unit prices only inside the same unit group.
- Show source, quote, date, evaluator outcome, and calculation path so a founder can challenge the result.
- Evaluate failure classes separately rather than reporting only an aggregate score.
- Keep the founder's review choice visibly human-authored and never convert it into a verified label.

## Misuse and boundaries

The tool is not financial, legal, or investment advice. It should not be used to coordinate prices, scrape
private accounts, build profiles of individuals, or treat competitor list prices as a command for what the
founder should charge. The intended use is a small, reviewable market-evidence task.

## Evidence still required before submission

- confirmed product-specific golden-set results;
- exact completion status for every external benchmark named on the project page, plus genuine saved-prediction
  evidence before publishing any score;
- a secrets scan of repository and video;
- the demo data-retention decision; and
- a final check that every deployed provider is on an allowed free/open-weight plan.

Preparation evidence already available, but not a substitute for those checks:

- the 25-case pricing review queue's URL audit found 20 reachable URLs, 3 successful redirects, and 2 cases
  requiring discovery (`evaluation/drafts/url_audit.json`); and
- the deployed performance report records three successful, different pricing-page workloads plus two earlier
  unsuccessful attempts (`docs/performance.md`). The `n=3` median is operational evidence, not an accuracy,
  time-saved or controlled concurrency result.

AVeriTeC, FinDER, BrowseComp-Plus and Fin-Fact remain separate component diagnostics. Their different tasks and
metrics must not be averaged into one product score.
