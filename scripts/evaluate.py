"""Score one offline golden-set run.  See docs/evaluation.md."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pricing_agent.evaluation import (
    LABELS,
    GoldenCase,
    Prediction,
    RecordedPredictionAdapter,
    load_cases,
    run_cases,
)


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _print_human(report: dict[str, Any]) -> None:
    print(f"Cases: {report['case_count']}")
    print("Labels:")
    for label in LABELS:
        row = report["labels"][label]
        print(
            f"  {label:16} precision {_percent(row['precision'])}  "
            f"recall {_percent(row['recall'])}  F1 {_percent(row['f1'])}  n={row['support']}"
        )
    print(f"Macro-F1: {_percent(report['macro_f1'])}")
    retrieval = ", ".join(
        f"R@{k} {_percent(value)}" for k, value in report["retrieval_recall_at"].items()
    )
    print(f"Retrieval: {retrieval or 'no scored cases'}")
    citations = report["citations"]
    print(
        f"Citation support: {citations['supported']}/{citations['total']} "
        f"({_percent(citations['precision'])})"
    )
    evaluator = report["evaluator"]
    print(
        f"Evaluator traps: {evaluator['traps_caught']}/{evaluator['planted_traps']} caught "
        f"({_percent(evaluator['trap_recall'])}); {evaluator['false_rejections']}/"
        f"{evaluator['clean_claims']} correct claims rejected "
        f"({_percent(evaluator['false_rejection_rate'])})"
    )
    prices = report["fabricated_prices"]
    cases = f" ({', '.join(prices['cases'])})" if prices["cases"] else ""
    print(f"Fabricated prices: {prices['count']}{cases}")
    units = report["unit_prices"]
    print(f"Unit prices: {units['correct']}/{units['total']} exact ({_percent(units['exact_match'])})")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Score pricing-agent predictions against its offline golden set"
    )
    parser.add_argument("gold", type=Path, help="team-confirmed golden cases in JSONL")
    parser.add_argument("predictions", type=Path, help="one prediction per golden case in JSONL")
    parser.add_argument("--recall-at", nargs="+", type=int, default=[1, 3, 5], metavar="K")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    report = run_cases(
        load_cases(args.gold, GoldenCase.from_dict),
        RecordedPredictionAdapter(load_cases(args.predictions, Prediction.from_dict)),
        recall_at=args.recall_at,
    )
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print_human(report)


if __name__ == "__main__":
    main()

