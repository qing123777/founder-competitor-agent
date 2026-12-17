"""Validate and score one recorded AVeriTeC run without model or network access."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pricing_agent.averitec import (
    VERDICTS,
    align_native_predictions,
    load_predictions,
    load_references,
    score_diagnostics,
    select_manifest,
)
from pricing_agent.benchmark_report import result_envelope


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _print_human(report: dict[str, Any]) -> None:
    print(f"Cases: {report['case_count']}")
    print("Native verdicts:")
    for verdict in VERDICTS:
        row = report["verdicts"][verdict]
        print(
            f"  {verdict:38} precision {_percent(row['precision'])}  "
            f"recall {_percent(row['recall'])}  F1 {_percent(row['f1'])}  n={row['support']}"
        )
    print(f"Verdict accuracy: {_percent(report['verdict_accuracy'])}")
    print(f"Verdict Macro-F1: {_percent(report['verdict_macro_f1'])}")
    retrieval = ", ".join(f"R@{k} {_percent(value)}" for k, value in report["exact_url_recall_at"].items())
    print(f"Exact-URL evidence retrieval: {retrieval or 'no scored cases'}")
    print("Official AVeriTeC score: not computed; run the native files through the upstream evaluator")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Score transparent diagnostics for native AVeriTeC references and predictions"
    )
    parser.add_argument("references", type=Path, help="official AVeriTeC development JSON")
    parser.add_argument("predictions", type=Path, help="recorded native prediction JSON")
    parser.add_argument("--manifest", type=Path, help="evaluate exactly the deterministic manifest cases")
    parser.add_argument("--recall-at", nargs="+", type=int, default=[1, 5, 10], metavar="K")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--model", help="recorded system model identifier (required with --json)")
    parser.add_argument("--model-revision", help="recorded model revision (required with --json)")
    args = parser.parse_args(argv)

    all_references = load_references(args.references)
    predictions = load_predictions(args.predictions)
    if args.manifest:
        references = select_manifest(all_references, args.manifest)
        if len(predictions) == len(all_references):
            all_predictions = align_native_predictions(all_references, predictions)
            by_id = {prediction.id: prediction for prediction in all_predictions}
            predictions = [by_id[case.id] for case in references]
        elif len(predictions) == len(references):
            predictions = align_native_predictions(references, predictions)
        else:
            parser.error(
                "with --manifest, the native prediction file must contain either the full reference split "
                "or exactly the selected manifest cases in manifest order"
            )
    else:
        references = all_references
        predictions = align_native_predictions(references, predictions)
    report = score_diagnostics(references, predictions, recall_at=args.recall_at)
    if args.json:
        if not args.model or not args.model_revision:
            parser.error("--json requires --model and --model-revision")
        envelope = result_envelope(
            benchmark="AVeriTeC",
            metrics=report,
            cases_path=args.references,
            manifest_path=args.manifest,
            model=args.model,
            model_revision=args.model_revision,
            mode="offline recorded predictions; local diagnostics",
            native_metrics_computed=False,
            retrieval_depth=max(args.recall_at),
        )
        print(json.dumps(envelope, indent=2, sort_keys=True))
    else:
        _print_human(report)


if __name__ == "__main__":
    main()
