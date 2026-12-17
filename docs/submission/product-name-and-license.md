# Product name and release recommendation

Status: recommendation prepared; the team still owns the final name and licence decision.

## Recommended name

**Agent Pricebook**

Tagline: **Competitor pricing, with receipts.**

Why it fits:

- says immediately that the product is about AI-agent pricing;
- “pricebook” describes a reference, not an automated pricing decision;
- works in the product header, demo narration and Devpost title; and
- avoids claiming that every price is verified or that the tool recommends what a founder should charge.

Alternatives, in preference order:

1. **Pricing Evidence Agent** — clearest and lowest-risk descriptive fallback, but less memorable.
2. **Founder Pricebook** — emphasizes the user, but does not say that the market is AI agents.
3. **Agent Pricing Scout** — approachable, but “scout” underplays the evaluator and citation workflow.

Names screened out because active products already use them: PriceTrace, PriceProof and RivalLens. This was a
basic web collision check on 2026-12-10, not a trademark or domain clearance. Do a proper legal/name check if
the hackathon prototype becomes a commercial product.

## Recommended licence and visibility

Use the **MIT License** for the team's original code, and make the repository public only after the final
secrets/history check. MIT matches the permissive licences already used by most runtime libraries and makes the
hackathon project easy for judges to run and reuse.

Important boundaries:

- the MIT licence covers only code and documentation the team owns;
- third-party packages retain their own licences;
- AVeriTeC and FinDER remain CC BY-NC 4.0, BrowseComp-Plus and Fin-Fact remain MIT, and none is relicensed by
  this repository;
- public vendor pages and saved run evidence are source material, not team-owned content; and
- API keys, deployment data and `.env` files must never be published.

The challenge requires a public code repository or workflow export. The simplest compliant route is therefore:

1. approve MIT;
2. add the standard `LICENSE` file;
3. complete the final secrets and history review;
4. make the GitHub repository public; and
5. replace the repository placeholder in the Devpost project page.

