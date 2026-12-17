# Submission review: machine precheck

Checked on 2026-12-13 (Asia/Singapore). This file records machine-verifiable evidence and recommendations
only. It does not fill any human verdict, reviewer, approval, retention, licence, release, or submission field.

## Wave 2 deployed evaluation review

Checked on 2026-12-14 (Asia/Singapore). All three target companies were recalled first and all three runs
finished. These are machine recommendations for team approval; the manifest remains `unconfirmed`, with the
human reviewer and date blank.

| Case | Machine recommendation | What the deployed result showed | Approval task |
| --- | --- | --- | --- |
| `real-callin-agency-minutes` | **Cannot verify** | Callin.io was recalled. The run extracted `$0.16 per minute`, five concurrent calls and 60 free minutes, but the evaluator labelled the material per-minute price `unknown`; the unit-price table therefore correctly left it unknown rather than presenting an unsupported number. | Approve **Cannot verify**, or override only if a teammate can independently confirm the current official `$0.16/minute` evidence. [Open run](https://pricing-app-4moo.onrender.com/#/runs/a74233f0-87e6-4730-a4b9-3cbc5879cce9). |
| `real-chatfuel-agency-credits` | **Fail** | Chatfuel was recalled and the run kept plan fees separate from AI-credit allowances. However, it labelled official prices from the same current pricing page as conflicting, described the monthly display as “annual price only”, and produced no usable monthly unit-price result. Those are material interpretation failures even though `$18/month`, `$216/year`, and `$20 AI credits/month` were extracted. | Approve **Fail**. [Open run](https://pricing-app-4moo.onrender.com/#/runs/0474d786-97ab-4e52-a8b7-7083d40f5922). |
| `real-tidio-support-conversations` | **Fail** | Tidio was recalled. The run verified `$33/month`, `$390/year`, and `50 AI + human conversations`, but the unit-price table treated the monthly plan fee itself as `33 USD` instead of calculating or withholding a per-conversation price. It also did not separate the AI and human conversation denominator. | Approve **Fail**. [Open run](https://pricing-app-4moo.onrender.com/#/runs/aea69614-cfc0-466f-bd7c-52ccc267c9cd). |

Observed target-run durations were 5:20 (Callin.io), 5:55 (Chatfuel), and 5:57 (Tidio). They are operational
timings only, not a controlled speed comparison or the time-saved result.

## Section 5: time-saved measurement

**Not scoreable yet.** The deployed Wave 1 runs provide agent-side operational evidence, but the protocol
requires one team member to produce the equivalent manual deliverable for the same product description and
the same three competitors. Target-completion timestamps observed during review are not substitutes for the
full agent-plus-review time required by the protocol.

Machine work that can be completed after the team supplies the manual and review timestamps:

- calculate absolute and percentage time saved;
- compare supported, unsupported/fabricated, unknown, and conflicting counts; and
- generate the one-case results paragraph with cold-start, rate-limit, inaccessible-page, and correction
  caveats.

## Section 6: submission-copy precheck

### Human Judgment

**Recommendation: approve after the final integrated UI smoke.** The division of responsibility matches the
implemented boundaries:

- competitor confirmation is the required human checkpoint (`src/pricing_agent/runs.py`,
  `web/src/CompetitorProposal.tsx`);
- the review page explicitly has no second sign-off step (`web/src/RunReview.tsx`);
- follow-up price advice is blocked in deterministic code (`src/pricing_agent/no_price.py`) and the UI exposes
  the check; and
- conflicts remain labelled as conflicts when the founder records a preference.

The final wording still needs a deployed smoke after the Basic/Advanced and search-expansion changes are in
the same deployed revision.

### Responsible AI

**Recommendation: changes required before approval.** Most claims are supported by code and documentation:

- the visitor limit uses a session identifier plus an HMAC-SHA256 network-address hash, not a raw address in
  the run-limit table (`src/pricing_agent/visitor_limit.py`);
- the fetch chain checks `robots.txt`, tries an ordinary request first, retries Scrapfly only for a bot check,
  and never logs in (`src/pricing_agent/fetching.py`); and
- credentials are read from environment variables and the targeted tracked-file scan found no real key or
  private-key material.

Required correction: Scrapfly's current official public page says **1,000 free credits on signup, no credit
card**. It does not confirm the current disclosure's **1,000 credits/month, renews** statement. Treat renewal
and the derived "about 40 pages/month" estimate as unverified until the signed-in account or current terms
settle them.

Still human/account-dependent:

- confirm the deployed models/providers are permitted free/open-weight resources under the contest rules;
- approve Scrapfly use after reviewing its current terms and the demo sites' terms;
- insert the chosen retention plan; and
- insert final evaluation results without describing the six-case pricing pilot as a broad accuracy study.

### Devpost project page

**Recommendation: do not publish yet.** The draft accurately avoids universal accuracy and speed claims, but
still needs the final product name, measured time-saved result, completed pricing-pilot result, genuine
AVeriTeC status/result, public repository URL, and video URL. The former 20-row knowledge-base audit was
retired with that feature (ADR 0007). The current
operational `n=3` timing paragraph is correctly described as a small operational sample rather than a
controlled performance result.

## Section 7: three-minute demo precheck

The proposed shot list totals exactly 3:00 and includes the required human checkpoint, live main/evaluator
progress, unit separation, an exact-passage citation, honest uncertainty, human-authored conflict review, and
the no-price-advice boundary.

Not yet machine-passable:

- the deployed header still shows `[Name]`;
- the closing time-saved/evaluation slate has no approved measurements;
- final integrated Basic/Advanced and search-expansion behavior has not been deployed and smoked;
- no final captioned video or signed-out YouTube/Vimeo link exists; and
- notification/credential hiding and 1080p readability require reviewing the actual recording.

## Section 8: release precheck

### Passed or evidenced

- Latest `main` CI for commit `2d2da9b77fae341efeebc9551cd13e22977d2c67` passed.
- `https://pricing-app-4moo.onrender.com/` returned HTTP 200 on 2026-12-13.
- `https://pricing-nli.onrender.com/` returned HTTP 200 with `{"status":"ready"}` by GET.
- The source and tests implement `Outside scope` history wording.
- The source has no second final sign-off checkpoint.
- Text-fragment URL construction has focused frontend tests; the Parloa deployed review also produced a clean
  `#:~:text=` citation URL.
- The targeted current-tree and Git-history credential-pattern scans found only intentional false positives:
  a clearly synthetic OpenRouter-shaped redaction fixture and the text `talkdesk-contact-center-seats`.

### Pending or blocked

- The deployed commit SHA is not exposed by a health/version endpoint, so HTTP success alone cannot prove the
  running revision.
- Basic/Advanced and true search expansion must be integrated together and re-smoked before those checklist
  rows can pass.
- PR #66 and any integration PR must be green and merged before recording the final SHA.
- A dedicated secret scanner such as Gitleaks/TruffleHog is not installed; the targeted pattern scan is useful
  evidence but not a full history/entropy scan.
- The demo/video must be checked for credentials and private operational data.
- Realistic-looking fixtures and saved evaluation artifacts need a final human publication review even though
  the credential-pattern hits inspected here were synthetic/non-secret.
- `LICENSE` must not be added until the team approves MIT.
- The GitHub repository is currently **private**, and no root `LICENSE` file exists. Repository visibility,
  logged-out installation, Devpost linkage, teammate invitations, video upload, and submission are external
  human/release actions.

## Approval-only return list

The team should receive only these decisions from Sections 5-8:

1. Approve or edit the Human Judgment copy after the integrated deployed smoke.
2. Approve the corrected Responsible AI disclosure, including Scrapfly's unconfirmed renewal and the chosen
   retention plan.
3. Approve the final measured time-saved calculation after supplying the manual timestamps.
4. Approve the final Devpost text after the result, repository, and video placeholders are filled.
5. Approve the final video after checking captions, privacy, readability, duration, and signed-out access.
6. Approve MIT licensing and public repository release.
7. Authorize the final Devpost submission and the post-judging shutdown/retention plan.
