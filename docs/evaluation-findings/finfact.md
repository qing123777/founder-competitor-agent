# Fin-Fact lane findings and safe optimization targets

## What this lane can establish

The adapter measures an evidence-conditioned text verifier against Fin-Fact's native `true`, `false`, and
`NEI` labels. It also verifies that the system abstains when the pinned dataset offers only an image or no
usable evidence. It cannot establish retrieval quality, pricing accuracy, or multimodal understanding.

The checked-in fixture is invented contract test data, so its perfect test score is not evidence of model
quality. The live results are below.

## Results (2026-12-17)

Goal: at least 60% right answers on the held-out text cases, without more unsupported true/false answers.

### How we kept it fair

| Set | Cases | Used for |
|---|---|---|
| Development (`deadline-22-manifest.json`) | 15 text + 7 no-evidence | Designing the first fix; only its failures were read |
| Tune (`tune-30-manifest.json`) | 30 text, 10 per label | Comparing fix variants; shares no case with the other two sets |
| Held-out (`heldout-52-manifest.json`) | 45 text + 7 no-evidence | Scored once per chosen fix; never read while choosing |

Each pick rule was written down before that group's tune results were seen.

### Fixes, in two groups

The fixes are split into two groups that do not depend on each other.

- **Group A, how the model is asked:** prompt and reply checks only, one model call per case.
- **Group B, how answers are produced:** wraps the Group A verifier without changing its prompt.

| Variant | What it changes |
|---|---|
| V0 strict (after1) | Copy the one sentence that settles the claim; keep true/false only if it is word-for-word in the evidence |
| V1 relaxed | Up to 3 quotes; a quote counts if 80% of its words are in one evidence sentence |
| V2 fact-check | V1, plus Fin-Fact's meaning of the labels: the evidence is a fact-check article, debunking means false, "mixture" or "unproven" means NEI |
| V4 fact-check + examples | V2, plus 3 short invented worked examples |
| V3 Groq first | V4, with `openai/gpt-oss-120b` on Groq tried before NVIDIA |
| V5 majority of 3 | V4, asked 3 times at temperature 0.7; keeps a label only if 2 of 3 agree, otherwise NEI |
| V6 NLI second opinion | Not run (see Limits) |

### Tune set results (30 text cases: 10 true, 10 false, 10 NEI)

| Variant | Right | F1 true / false / NEI | Overclaims (of 10) | True/false mixed up | Too cautious (of 20) | Calls |
|---|---|---|---|---|---|---|
| V0 strict | 11 (37%) | 0.40 / 0.33 / 0.37 | 5 | 2 | 12 | 32 |
| V1 relaxed | 12 (40%) | 0.44 / 0.35 / 0.40 | 5 | 3 | 10 | 30 |
| V2 fact-check | 14 (47%) | 0.29 / 0.55 / 0.50 | 4 | 4 | 8 | 30 |
| **V4 fact-check + examples** | **16 (53%)** | 0.47 / 0.57 / 0.55 | 4 | 4 | 6 | 31 |
| V3 Groq first | 16 (53%) | 0.63 / 0.64 / 0.25 | 8 | 2 | 4 | 30 |
| V5 majority of 3 | 13 (43%) | 0.37 / 0.45 / 0.45 | 5 | 5 | 7 | about 95 |

Overclaim: an NEI case answered true or false. Too cautious: a true or false case answered NEI.

**Group A rule:** the best tune accuracy among V1, V2 and V4, with at most V0's overclaims + 2 (so 7 or fewer).
Ties go to fewer overclaims. If nothing beats V0, keep V0. **Chosen: V4** (16 of 30, 4 overclaims).

**Group B rule:** the best tune accuracy among V4 alone, V3 and V5, with at most V4's overclaims + 2 (so 6 or
fewer). Ties go to fewer calls. **Chosen: V4 alone.** V3 matched V4's 16 but had 8 overclaims. V5 got 13. So
Group B adds nothing, and there is no separate Group B run on the held-out set: it would be the Group A run.

### Held-out results (45 text cases + 7 no-evidence cases)

| | Before | After1 (strict quote) | Group A (V4) = Group B |
|---|---|---|---|
| Right answers (of 45) | 22 (49%) | 21 (47%) | 23 (51%) |
| F1: true / false / NEI | 0.57 / 0.48 / 0.42 | 0.35 / 0.48 / 0.52 | 0.62 / 0.48 / 0.40 |
| "Can't tell" with no usable evidence (of 7) | 7 | 7 | 7 |
| **Overclaims (of 15)** | **8** | **3** | **10** |
| True and false mixed up | 4 | 2 | 7 |
| Too cautious (of 30) | 11 | 19 | 5 |
| Model calls | 45 | 48 | 48 |

Model: `nvidia/nemotron-3.5-super-vl-120b-a12b` on NVIDIA's free API, reply limit 4,096 tokens. When it gave no
usable reply, the backup `openai/gpt-oss-120b` on Groq answered.

**What it means.** We did not reach 60%. The best fix reached 51% (23 of 45), up from 49%, which is within
chance on 45 cases. It looked better on the tune set (53%) than on the held-out set, as small samples often do.
The fact-check wording made the model commit to answers again: too-cautious answers fell from 19 to 5. But
overclaims rose from 3 to 10 and true/false mix-ups from 2 to 7. For Scout, a wrong "verified" is worse than an
honest "unknown", so the strict-quote version (after1) stays the safer choice for the product. Group A is the
better choice only when accuracy matters more than overclaiming.

### Limits

- Small samples: 30 tune and 45 held-out text cases. A difference of 2 or 3 answers can be chance.
- One run per variant. Tune and held-out results moved differently, which is what small samples do.
- One model family for most answers. These are local diagnostics on evidence the dataset supplies, not an
  official Fin-Fact score and not a pricing-accuracy result.
- V6 (NLI second opinion) was not run. Our NLI model is a small sentence-pair model on a free server that
  sleeps when idle. It judges one sentence against another, which fits fact-check articles poorly.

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
