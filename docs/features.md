# Features

Candidate features unless marked as chosen. None is proven until tested.

## Evidence matrix and review cards (chosen)

The founder sees claims in an evidence matrix, reviews flagged claims on review cards, and gets a decision record. See `docs/adr/0001-evidence-matrix-and-review-cards.md`.

After the comparison, the founder either presses a review button or types a decision in a text box. The founder chooses which.

## Honest source fallback

When the official page cannot be read, the agent says so and shows where each value came from. It never fills the gap silently from another source.

| Situation | Behaviour |
|---|---|
| Official page blocks agents or needs a login | Do not bypass it (decided). Label the official value unknown and record the reason |
| Only a third-party figure is available | Keep the label unknown. Show the figure as a note with its source and date |
| Only an old snapshot of the official page is available | Show it with its date. Label it outdated unless a newer source confirms it |

Why it may stand out: in a [vendor benchmark](https://siteline.ai/blog/ai-agent-software-benchmark/), runs with access errors took 58% of content from third parties, against 12% for runs without errors. Whether other tools disclose this is untested.
