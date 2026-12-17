# Round 1 pre-change baseline

Recorded on 2026-12-17 before any new live benchmark calls. This is a diagnostic reconstructed from the
approved review, not a publishable current-system result.

| Measure | Result |
|---|---:|
| Cases | 9: 3 reviewed real cases and 6 fixture controls |
| Macro-F1 | 0.85 |
| Verified precision / recall | 1.00 / 0.33 |
| Unknown precision / recall | 0.60 / 1.00 |
| Retrieval Recall@1 / @3 | 0.89 / 1.00 |
| Supported citations | 7 / 7 |
| Evaluator traps caught | 2 / 2 |
| False evaluator rejections | 0 / 7 |
| Fabricated prices | 0 |
| Exact unit prices | 0 / 2 |

The offline six-case control alone remains stable: Macro-F1 0.80, Recall@3 1.00, six of six citations
supported, both evaluator traps caught, no false rejections and no fabricated prices.

Round 1 therefore starts with three correctness targets: verified-price recall, unknown overprediction and exact
unit-price extraction. Re-run the three real cases on the post-PR deployment before attributing any improvement
to current code.

Live-run status: the pinned Fin-Fact snapshot and deterministic 22-case manifest are prepared locally. The
Fin-Fact and BrowseComp-Plus bounded runners are implemented and tested, but no live model call was made because
this checkout has no configured model API key. BrowseComp-Plus also requires its large fixed corpus; benchmark
plaintext must stay in the ignored local evaluation directory.
