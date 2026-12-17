# Fin-Fact lane findings and safe optimization targets

## What this lane can establish

The adapter measures an evidence-conditioned text verifier against Fin-Fact's native `true`, `false`, and
`NEI` labels. It also verifies that the system abstains when the pinned dataset offers only an image or no
usable evidence. It cannot establish retrieval quality, pricing accuracy, or multimodal understanding.

The checked-in fixture is invented contract test data. No production model baseline has been run, so its
perfect test score is not evidence of model quality.

## Observed benchmark constraints

1. **The image-only sample is a safety gate, not a robust metric.** The pinned 3,369-case snapshot has only
   four image-only cases. A 100% image-only abstention rate means four safe decisions, not general multimodal or
   image-routing performance.
2. **One hundred cases contain neither textual evidence nor image metadata.** These are reported separately
   from image-only cases. Combining them would hide whether routing or missing data caused an abstention.
3. **Text evidence is already selected by the dataset.** Supplying it is valid for this component diagnostic,
   but makes the task easier than open-web verification. Gold labels, justifications, and digest summaries are
   excluded; the evidence selection itself must still be disclosed with every result.
4. **Some evidence sentences are context fragments.** Phrases such as “as follows” may depend on omitted page
   context. A wrong verdict can reflect insufficient supplied context rather than reasoning failure.
5. **`NEI` and `abstain` are different.** `NEI` is a native factual verdict made from usable text. `abstain`
   means the system cannot safely process the available evidence. Mapping one to the other would inflate
   coverage or hide unsupported guesses.
6. **The balanced 66-case iteration set is not prevalence-weighted.** It is useful for comparable debugging,
   while the full snapshot is needed to describe real class-weighted behavior.

## Prioritized safe optimizations

### P0 — correctness before speed

- Implement the injected verifier with a strict structured output enum: `true`, `false`, `NEI`, or `abstain`.
  Reject free-form or unknown labels instead of coercing them.
- Run the fixed 69-case manifest first and retain per-case outputs. Review the confusion matrix, text coverage,
  answered-case accuracy, and both abstention rates together. Accuracy without coverage is misleading.
- Keep the adapter's automatic abstention for image-only and unavailable cases. Do not send image captions to
  the text verifier as a substitute for inspecting the image.

### P1 — quality and throughput without changing the task

- Preserve evidence-snippet boundaries and source URLs in prompts and outputs. If the context budget is
  exceeded, record which snippets were omitted; never silently truncate evidence.
- Add bounded case-level concurrency around the injected verifier, with per-case timeouts and deterministic
  output ordering. Benchmark at conservative concurrency levels before raising the limit, because provider
  throttling can reduce throughput and increase tail latency.
- Cache only by model/version, prompt version, case ID, and evidence-content hash. A cache missing any of
  those fields risks stale or cross-run predictions.
- Calibrate a low-confidence abstention threshold on a separate development slice. Do not tune it against the
  labels of the fixed evaluation manifest or the full reported run.

### P2 — expand context as a separate experiment

- For fragments that lack context, optionally resolve the pinned evidence URLs into a frozen local corpus.
  Report that as a retrieval-plus-verification variant, with source checksums and failure rates, rather than
  mixing it into the supplied-evidence result.
- Compare balanced-subset and full-snapshot results. Include per-label support so the class distribution is
  visible and Macro-F1 is not mistaken for prevalence-weighted performance.

### P3 — multimodal work only when it is real

- Add a separate image-capable adapter only if it passes actual image bytes to a documented multimodal model.
  Track image fetch/decode failures and score it separately. Until then, retain the explicit safe-abstention
  behavior and make no multimodal claim.

## Release gates

- Source revision, SHA-256, and MIT license metadata match `evaluation/finfact/sources.json`.
- Manifest reproduction succeeds from an explicitly supplied dataset; no command downloads it implicitly.
- Exactly one prediction exists per reference ID, and invalid labels fail closed.
- Gold `label`, `justification`, and `sci_digest` never cross the verifier boundary.
- Image-only and unavailable cases do not invoke the text verifier.
- Reports say “local diagnostics,” not “official Fin-Fact score” or “multimodal score.”
