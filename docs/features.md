# Features

Candidate features unless marked as chosen. None is proven until tested.

## Evidence matrix and review cards (chosen, to be tested)

The founder sees claims in an evidence matrix, reviews conflicting claims on review cards, and gets a decision record. See `docs/adr/0001-evidence-matrix-and-review-cards.md`.

After the comparison, the founder either presses a review button or types a decision in a text box. The founder chooses which.

Each claim shows its label and an inline citation. The citation opens the exact quote on the source page, not just the page, because exact passages roughly halve checking time (see "Time saved estimates" in `docs/research-summary.md`).

A review card asks: "Which source do you trust, or do you leave it in doubt?" The answer changes the result (decided 2026-11-15). Picking one source makes the comparable bill use that value. Leaving it in doubt gives that competitor a low and a high bill. The decision record keeps the answer. The claim keeps its conflicting label, with a note of the founder's pick, because the founder chose it and the agent did not verify it. Only conflicting claims get a card (decided 2026-11-15). All cards show at once on the review screen, before the sign-off. Each starts as "leave in doubt", so the founder changes only the ones they are sure about, and the sign-off never waits on the cards (decided 2026-11-29; prototype on branch `prototype-review-cards`, variant A). An outdated claim needs no judgment: the cell shows the newer value with its own label, and the older one stays as a note labelled outdated, with its source and date (decided 2026-11-16). The golden set scores both: the newer value is used, and the older one is labelled outdated.

## Comparable bill (chosen)

The founder enters a typical customer's monthly usage. For each competitor, code works out what that customer would pay per month from the competitor's public prices.

- Use only prices from claims in the evidence matrix. A conflicting price gives a low and a high bill, unless the founder picked one source on its review card; then the bill uses that value. An unknown price gives an unknown bill, with the reason.
- Show how each bill was worked out. When a bill needs a usage number the founder has not given, such as minutes per call, the agent asks the founder before working it out and never guesses. These questions do not count toward the limit of 3 direction questions.
- Compare at most 3 competitors per run (decided 2026-11-29, was 5: fewer model calls on the free tiers, faster runs). The competitor proposal (#11) still allows 5 and must change.
- The bill describes the market. It never suggests the founder's price (`docs/adr/0002-no-price-recommendation.md`).

Why it may stand out: AI agent pricing mixes seats, credits and usage, so list prices cannot be compared directly. Evidence is in `docs/problem-statement.md`.

## Debate (later version, not in the first version)

Decided 2026-11-21: the first version ships without the debate. The founder's review of the evidence matrix is the human checkpoint. The notes below stay for a later version.

After the founder writes a decision, one AI argues for it and one against, and the founder judges. See `docs/adr/0003-debate-with-founder-as-judge.md`.

- Each side cites only claims and comparable bills in the evidence matrix, by ID, checked in code.
- Each side makes at most 3 points, short enough to read in about a minute.
- Neither side names a price.

- One round: one argument for, one against (decided 2026-11-15).
- When the evidence is one-sided, the opposing side says plainly that it has no strong case. It then lists the unknown and conflicting claims the founder may want to check. It never invents an attack.

- Pressing "I've reviewed this" instead of typing a decision skips the debate, because there is no reason to argue about. The decision record says "not debated" (decided 2026-11-15).

## Honest source fallback (chosen)

When the official page cannot be read, the agent says so and shows where each value came from. It never fills the gap silently from another source.

| Situation | Behaviour |
|---|---|
| Official page blocks agents or needs a login | If a bot check blocks it, retry once through a scraping API (`docs/adr/0004-scraping-api-for-bot-blocked-pages.md`). If it still fails, or needs a login, label the official value unknown and record the reason. The bill is unknown. There is no paste box: the founder cannot enter a price for any unknown claim (decided 2026-11-21, replacing the 2026-11-16 paste box; the team's assumption: if the agent cannot find a source, the founder usually cannot either) |
| Official page and a third-party figure differ on list price | The official page wins: label it verified, with no review card. Keep the third-party figure as a note with its source and date |
| Only a third-party figure is available | Label it unknown, with the reason and the figure next to the label, such as "unknown · third-party only: $39 (G2, 2026-03)". The bill is unknown |
| Only third-party figures, two or more, agreeing or not | Still unknown, because third-party sources cannot settle a list price. List every figure with its source, such as "unknown · third-party only: $39 (G2), $45 (Capterra)" (decided 2026-11-21) |
| Two official pages disagree, such as the pricing page and an FAQ | The newer one is verified; the older one stays as a note labelled outdated. If they have the same date or no date, label it conflicting, with a review card (decided 2026-11-21) |
| The evaluator agent finds the quote does not support the claim, and no other source does | Label it unknown, with the reason "source does not support the claim" (decided 2026-11-21) |
| Monthly and annual prices differ | Not a conflict: they are two claims. The comparable bill uses the monthly price (decided 2026-11-21) |
| Only an archived copy of the official page is available | Label it unknown, with the reason and the old value next to the label, such as "unknown · only an old copy: $29 (2025-05)". The bill is unknown |

Why it may stand out: in a [vendor benchmark](https://siteline.ai/blog/ai-agent-software-benchmark/), runs with access errors took 58% of content from third parties, against 12% for runs without errors. Whether other tools disclose this is untested.
