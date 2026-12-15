# Features

Candidate features unless marked as chosen. None is proven until tested.

## Evidence matrix and review cards (chosen, to be tested)

The founder sees claims in an evidence matrix and reviews conflicting claims on review cards. The competitor confirmation before the search is the workflow's human checkpoint; there is no second final sign-off step (changed 2026-12-10). See `docs/adr/0001-evidence-matrix-and-review-cards.md`.

Each claim shows its label and an inline citation. The citation opens the exact quote on the source page, not just the page, because exact passages roughly halve checking time (see "Time saved estimates" in `docs/research-summary.md`).

A review card asks: "Which source do you trust, or do you leave it in doubt?" The answer changes the result (decided 2026-11-15). Picking one source makes the unit price use that value. Leaving it in doubt gives that competitor a low and a high unit price. The claim keeps its conflicting label, with a note of the founder's pick, because the founder chose it and the agent did not verify it. Only conflicting claims get a card, one card per fact the official pages disagree on, with one side per source. Answers remain editable and each starts as "leave in doubt", so the founder changes only the ones they are sure about. An outdated claim needs no judgment: the cell shows the newer value with its own label, and the older one stays as a note labelled outdated, with its source and date. The golden set scores both: the newer value is used, and the older one is labelled outdated.

## Unit prices (chosen)

For each competitor's plan, code works out what one unit of its pricing unit costs, from the competitor's public prices. The founder enters no usage (decided 2026-11-29). A plan price with included usage is divided by the included amount ($49 for 1,000 conversations is $0.049 per conversation); a pay-as-you-go or per-extra-unit price is used as listed; a per-seat price is a price per seat. A plan with a seat price and included usage appears in both groups. Unit prices are shown in one table grouped by pricing unit, and are compared only within a group.

- Use only prices from claims in the evidence matrix. A conflicting price gives a low and a high unit price, unless the founder picked one source on its review card; then the unit price uses that value. An unknown price gives an unknown unit price, with the reason. Annual-only prices and "contact sales" are unknown, with the reason. An outdated claim is replaced by its newer claim. A unit that matches no other forms its own group.
- Show how each unit price was worked out, with links to the claims it came from.
- Compare at most 3 competitors per run (decided 2026-11-29, was 5: fewer model calls on the free tiers, faster runs). The competitor proposal and confirmation (#11) keep 3 since #22.
- A unit price describes the market. It never suggests the founder's price (`docs/adr/0002-no-price-recommendation.md`).

Why it may stand out: AI agent pricing mixes seats, credits and usage, so list prices cannot be compared directly. Evidence is in `docs/problem-statement.md`.

## Competitor search expansion (chosen)

The initial proposal ranks up to eight candidates and shows the closest three. “Reveal stored candidates”
opens the entire remaining stored pool in the browser and performs no network or model work. A separate
“Search for 8–10 more candidates” action performs one additional web search and model interpretation pass,
then removes candidates already present by domain or name and appends up to ten new
ranked candidates. Search providers may return fewer than eight usable, non-duplicate companies; the system
does not invent candidates to fill the target. Detailed pricing-page research and evaluator checks still run
only for the one to three competitors the founder confirms.

## Debate (later version, not in the first version)

Decided 2026-11-21: the first version ships without the debate. Competitor confirmation is the current human checkpoint. The notes below stay for a later version.

After the founder writes a decision, one AI argues for it and one against, and the founder judges. See `docs/adr/0003-debate-with-founder-as-judge.md`.

- Each side cites only claims and unit prices in the evidence matrix, by ID, checked in code.
- Each side makes at most 3 points, short enough to read in about a minute.
- Neither side names a price.

- One round: one argument for, one against (decided 2026-11-15).
- When the evidence is one-sided, the opposing side says plainly that it has no strong case. It then lists the unknown and conflicting claims the founder may want to check. It never invents an attack.

- A later debate starts only when the founder explicitly records a decision to debate.

## Honest source fallback (chosen)

When the official page cannot be read, the agent says so and shows where each value came from. It never fills the gap silently from another source.

| Situation | Behaviour |
|---|---|
| Official page blocks agents or needs a login | If a bot check blocks it, retry once through a scraping API (`docs/adr/0004-scraping-api-for-bot-blocked-pages.md`). If it still fails, or needs a login, label the official value unknown and record the reason. Its unit price is unknown. There is no paste box: the founder cannot enter a price for any unknown claim (decided 2026-11-21, replacing the 2026-11-16 paste box; the team's assumption: if the agent cannot find a source, the founder usually cannot either) |
| Official page and a third-party figure differ on list price | The official page wins: label it verified, with no review card. Keep the third-party figure as a note with its source and date |
| Only a third-party figure is available | Label it unknown, with the reason and the figure next to the label, such as "unknown · third-party only: $39 (G2, 2026-03)". The unit price is unknown |
| Only third-party figures, two or more, agreeing or not | Still unknown, because third-party sources cannot settle a list price. List every figure with its source, such as "unknown · third-party only: $39 (G2), $45 (Capterra)" (decided 2026-11-21) |
| Two official pages disagree, such as the pricing page and an FAQ | The newer one is verified; the older one stays as a note labelled outdated. If they have the same date or no date, label it conflicting, with a review card (decided 2026-11-21). Values from one page are tiers, never a conflict (ADR 0009) |
| The evaluator agent finds the quote does not support the claim, and no other source does | Label it unknown, with the reason "source does not support the claim" (decided 2026-11-21) |
| Monthly and annual prices differ | Not a conflict: they are two claims. The unit price uses the monthly price (decided 2026-11-21) |
| Only an archived copy of the official page is available | Label it unknown, with the reason and the old value next to the label, such as "unknown · only an old copy: $29 (2025-05)". The unit price is unknown |

Why it may stand out: in a [vendor benchmark](https://siteline.ai/blog/ai-agent-software-benchmark/), runs with access errors took 58% of content from third parties, against 12% for runs without errors. Whether other tools disclose this is untested.
