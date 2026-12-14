# Post-merge release checklist

Use this after PR #60 merges. It keeps deployment verification separate from human evaluation and submission
publication.

## Deploy and smoke test

- [x] Confirm CI on `main` is green and record the deployed commit SHA: `2d2da9b77fae341efeebc9551cd13e22977d2c67`.
- [x] Wait for Render to serve that revision; confirm the home page returns HTTP 200.
- [ ] Verify Basic is the default view and Advanced reveals the full evidence detail.
- [ ] Verify “Show more candidates” reveals stored alternatives without starting another search.
- [ ] Confirm the initial competitor selection is the only required human checkpoint.
- [ ] Confirm there is no final sign-off section.
- [ ] Open a citation containing a text fragment and confirm the stored source uses the clean canonical URL.
- [ ] Confirm an out-of-scope run is labelled “Outside scope,” not “Waiting for you.”
- [ ] Run one bounded deployed smoke case only if public quota remains; preserve its run ID and usage report.

## Integrated follow-up

- [x] Rebase the prepared readiness work into the integration branch.
- [x] Run the complete CI suite on the integration commit.
- [x] Include the n=3 evidence, source corrections and submission updates in integration PR #60.
- [x] Merge only after the generated KB audit and documentation match the corrected seed.

## Public release

- [ ] Team approves the product name and replaces every `[TEAM INPUT: final product name]` / `[Name]`.
- [ ] Team approves MIT and adds the standard licence text.
- [ ] Run a final tracked-file and Git-history secret scan; do not publish keys or realistic credential fixtures.
- [ ] Decide whether the old fake-looking fixture in history requires a rewrite before publication.
- [ ] Make the repository public and verify installation instructions from a logged-out browser.
- [ ] Replace the Devpost repository placeholder with the public URL.

## Submission

- [ ] Time a manual three-competitor check and the equivalent agent-plus-review workflow.
- [ ] Fill the Time-Saved Report without counting only model execution time.
- [ ] Complete the low-bandwidth evaluation pilot and identify it as a pilot, not the 25-case result.
- [ ] Record the knowledge-base human verdicts; automation suggestions do not count as approval.
- [ ] Record and upload the three-minute demo showing the initial human checkpoint.
- [ ] Replace every remaining `[TEAM INPUT]` and verify all public links while logged out.
- [ ] Submit before **2026-12-18 17:00 Europe/Paris**; use the earlier detailed deadline rather than the
  conflicting 23:00 banner.

