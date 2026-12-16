# Human Judgment

Status: submission-ready draft; recheck against the final interface and video.

## The division of responsibility

| Stage | Agent responsibility | Human responsibility | Why the human keeps this decision |
|---|---|---|---|
| Product description | Interpret the stated product and propose relevant competitors | Describe the product and correct misunderstandings | Relevance depends on the founder's intended customer and job-to-be-done |
| Competitor confirmation | Rank candidates, check their public links, and run one bounded extra discovery pass when fewer than three links answer; keep failed links visible with their reasons | Confirm, remove, replace, or reveal alternatives before the pricing investigation | The founder decides which market frame is meaningful. This is the workflow's required human checkpoint |
| Evidence collection | Read public pages, save what was read, extract claims, and run evaluator checks | Inspect labels and open citations where a claim matters | Automation can miss context, images, changing pages, or inaccessible evidence |
| Conflicting official sources | Keep both values visible and explain why neither automatically wins | Pick a source or leave the value in doubt | A preference is a human judgment, not machine verification. The claims remain labelled `conflicting` |
| Unit prices | Calculate comparable per-unit figures only from recorded evidence | Decide whether the comparison is useful for the founder's own product | Equivalent arithmetic does not make two products strategically equivalent |
| Launch pricing | Provide evidence-grounded answers about competitors | Choose the product's pricing unit and price | The agent is deliberately prohibited from recommending a price |

## The checkpoint shown in the demo

The demo must pause on the competitor-confirmation screen long enough to show that the founder can challenge
the proposal. Before this checkpoint, the app may open candidate links only to check whether they answer; it
does not extract prices or claims. Confirming the candidates authorizes the pricing investigation. The video
should remove or replace at least one candidate, or reveal the stored alternatives, rather than clicking
through without review.

## What a founder can challenge later

- Open any citation and compare the claim with the highlighted saved passage.
- See why evidence is labelled verified, company-claimed, outdated, conflicting, or unknown.
- Change a review-card answer when official sources disagree.
- Leave a conflict unresolved; the UI then keeps a low/high unit-price range rather than forcing certainty.
- Ask follow-up questions constrained to the recorded evidence.

## What the agent never decides

- what the founder should charge;
- which pricing model is strategically best;
- whether an unresolved source conflict should be ignored;
- whether an inaccessible page can be treated as proof; or
- whether a marketing superlative is independently true.

This boundary is enforced both in the interface and by checking follow-up answers for price advice.
