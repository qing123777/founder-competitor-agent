"""Score a recorded Fin-Fact text-verification run without model or network access."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pricing_agent.benchmark_report import result_envelope
from pricing_agent.finfact_evaluation import (
    NATIVE_LABELS,
    load_predictions,
    load_references,
    score_diagnostics,
    select_manifest,
)


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _print_human(report: dict[str, Any]) -> None:
    print(f"Cases: {report['case_count']} ({report['text_case_count']} with text evidence)")
    for label in NATIVE_LABELS:
        row = report["native_labels"][label]
        print(
            f"  {label:5} precision {_percent(row['precision'])}  recall {_percent(row['recall'])}  "
            f"F1 {_percent(row['f1'])}  n={row['support']}"
        )
    print(f"Native-label accuracy (text only): {_percent(report['native_label_accuracy'])}")
    print(f"Native-label Macro-F1 (text only): {_percent(report['native_label_macro_f1'])}")
    print(f"Text answer coverage: {_percent(report['text_answer_coverage'])}")
    print(
        "Image-only safe abstention: "
        f"{report['image_only_safe_abstentions']}/{report['image_only_case_count']} "
        f"({_percent(report['image_only_safe_abstention_rate'])})"
    )
    print(
        "No-evidence safe abstention: "
        f"{report['unavailable_safe_abstentions']}/{report['unavailable_case_count']} "
        f"({_percent(report['unavailable_safe_abstention_rate'])})"
    )
    print("Official or multimodal Fin-Fact score: not computed")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--manifest", type=Path, help="evaluate exactly the deterministic manifest cases")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--model", help="recorded system model identifier (required with --json)")
    parser.add_argument("--model-revision", help="recorded model revision (required with --json)")
    args = parser.parse_args(argv)
    references = load_references(args.references)
    predictions = load_predictions(args.predictions)
    if args.manifest:
        references = select_manifest(references, args.manifest)
        selected = {case.id for case in references}
        predictions = [prediction for prediction in predictions if prediction.case_id in selected]
    report = score_diagnostics(references, predictions)
    if args.json:
        if not args.model or not args.model_revision:
            parser.error("--json requires --model and --model-revision")
        envelope = result_envelope(
            benchmark="Fin-Fact",
            metrics=report,
            cases_path=args.references,
            manifest_path=args.manifest,
            model=args.model,
            model_revision=args.model_revision,
            mode="offline evidence-conditioned text verification",
            native_metrics_computed=True,
        )
        print(json.dumps(envelope, indent=2, sort_keys=True))
    else:
        _print_human(report)


if __name__ == "__main__":
    main()
