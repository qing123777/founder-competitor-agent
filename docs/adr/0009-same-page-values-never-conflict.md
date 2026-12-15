---
status: accepted
---

# Values from one page never conflict, and the founder can say a conflict is not real

On the live demo (2026-12-15) a Betterment review card asked the founder to judge "$1–$2 million: 0.15% annual fee" against another fee from the same page, `betterment.com/pricing/`. Both were right: they were two tiers of one price. The card showed one side only, since cards group sides by source.

Decided by the owner on 2026-12-15:

- `labels.settle` compares official pages by all the values each shows. Values from one page are tiers or variants and never conflict with each other; they keep the label they would get alone. `review_cards.cards` makes no card with fewer than two sources.
- Every review card offers a third answer, "Not a real conflict: both values are right", stored as `claims.founder_dismissed`. Picking a side or leaving it in doubt clears it.
- Dismissed claims keep the label `conflicting` in the database, since the agent did not verify the founder's choice. The page shows them with a grey "your call" tag, never "verified". Unit prices count each value as its own price, with no low and high.

What this does not catch: two pages that show different tiers of one price still conflict. The founder can then answer "Not a real conflict".
