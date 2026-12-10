"""Validate and score one recorded AVeriTeC run without model or network access."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pricing_agent.averitec import VERDICTS, load_predictions, load_references, score_diagnostics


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
    parser.add_argument("--recall-at", nargs="+", type=int, default=[1, 5, 10], metavar="K")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    report = score_diagnostics(
        load_references(args.references), load_predictions(args.predictions), recall_at=args.recall_at
    )
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print_human(report)


if __name__ == "__main__":
    main()
