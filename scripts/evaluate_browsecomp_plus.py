"""Evaluate one recorded BrowseComp-Plus diagnostic run entirely offline."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pricing_agent.benchmark_report import result_envelope
from pricing_agent.browsecomp_evaluation import load_cases, load_predictions, score_diagnostics


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _print_human(report: dict[str, Any]) -> None:
    print(f"Cases: {report['case_count']}")
    print(f"Normalized exact-answer match: {_percent(report['answer_exact_match'])}")
    retrieval = report["retrieval"]
    print(
        "Evidence retrieval: "
        + ", ".join(f"R@{k} {_percent(value)}" for k, value in retrieval["evidence_recall_at"].items())
        + f", nDCG@10 {_percent(retrieval['evidence_ndcg_at_10'])}"
    )
    print(
        "Gold retrieval: "
        + ", ".join(f"R@{k} {_percent(value)}" for k, value in retrieval["gold_recall_at"].items())
        + f", nDCG@10 {_percent(retrieval['gold_ndcg_at_10'])}"
    )
    citations = report["citations"]
    print(
        f"Citations: precision {_percent(citations['macro_precision'])}, "
        f"recall {_percent(citations['macro_recall'])}, F1 {_percent(citations['macro_f1'])}, "
        f"case coverage {_percent(citations['case_coverage'])}"
    )
    print("Official BrowseComp-Plus score: not computed; this is a local fixed-corpus diagnostic only")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Score a recorded BrowseComp-Plus run without network access"
    )
    parser.add_argument("cases", type=Path, help="local decrypted reference JSON/JSONL")
    parser.add_argument("predictions", type=Path, help="recorded diagnostic predictions")
    parser.add_argument("--manifest", type=Path, help="optional manifest limiting evaluation to selected IDs")
    parser.add_argument("--recall-at", nargs="+", type=int, default=[5, 10, 100], metavar="K")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--model", help="recorded system model identifier (required with --json)")
    parser.add_argument("--model-revision", help="recorded model revision (required with --json)")
    args = parser.parse_args(argv)

    cases = load_cases(args.cases)
    predictions = load_predictions(args.predictions)
    if args.manifest:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        ids = manifest.get("selection", {}).get("query_ids")
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise ValueError("manifest selection.query_ids must be a list of strings")
        selected = set(ids)
        cases = [case for case in cases if case.id in selected]
        predictions = [prediction for prediction in predictions if prediction.id in selected]
        if len(cases) != len(selected):
            raise ValueError("manifest contains query IDs absent from the reference file")
    report = score_diagnostics(cases, predictions, recall_at=args.recall_at)
    if args.json:
        if not args.model or not args.model_revision:
            parser.error("--json requires --model and --model-revision")
        envelope = result_envelope(
            benchmark="BrowseComp-Plus",
            metrics=report,
            cases_path=args.cases,
            manifest_path=args.manifest,
            model=args.model,
            model_revision=args.model_revision,
            mode="offline fixed-corpus local diagnostics",
            native_metrics_computed=False,
            retrieval_depth=max(args.recall_at),
        )
        print(json.dumps(envelope, indent=2, sort_keys=True))
    else:
        _print_human(report)


if __name__ == "__main__":
    main()
