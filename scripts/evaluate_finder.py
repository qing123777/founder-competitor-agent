"""Evaluate a recorded FinDER run offline, with optional recorded RAGAS judgments."""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Sequence
from pathlib import Path

from pricing_agent.benchmark_report import result_envelope
from pricing_agent.finder_evaluation import (
    load_cases,
    load_judge_scores,
    load_predictions,
    score_offline,
    select_manifest,
)


def _select_recorded[T](
    items: Sequence[T], ids: Sequence[str], *, name: str, item_id: Callable[[T], str]
) -> list[T]:
    """Select a full recorded file in manifest order without hiding malformed duplicates or omissions."""
    by_id = {item_id(item): item for item in items}
    if len(by_id) != len(items):
        raise ValueError(f"{name} ids must be unique")
    if missing := [item for item in ids if item not in by_id]:
        raise ValueError(f"missing {name}: {', '.join(missing)}")
    return [by_id[item] for item in ids]


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--manifest", type=Path, help="evaluate only the deterministic manifest cases")
    parser.add_argument("--judge-scores", type=Path, help="recorded per-case RAGAS scores (0..1)")
    parser.add_argument("--recall-at", nargs="+", type=int, default=[1, 5, 10])
    parser.add_argument("--model", required=True, help="recorded system model identifier")
    parser.add_argument("--model-revision", required=True, help="recorded model revision")
    parser.add_argument(
        "--corpus-revision", required=True, help="revision identifier of the independently frozen 10-K corpus"
    )
    parser.add_argument(
        "--corpus-sha256", required=True, help="SHA-256 of the independently frozen 10-K corpus export"
    )
    args = parser.parse_args(argv)
    invalid_hash = len(args.corpus_sha256) != 64 or any(
        char not in "0123456789abcdefABCDEF" for char in args.corpus_sha256
    )
    if invalid_hash:
        parser.error("--corpus-sha256 must be exactly 64 hexadecimal characters")
    references = load_cases(args.references)
    predictions = load_predictions(args.predictions)
    judge_bundle = load_judge_scores(args.judge_scores) if args.judge_scores else None
    if args.manifest:
        references = select_manifest(references, args.manifest)
        selected_ids = [case.id for case in references]
        predictions = _select_recorded(
            predictions, selected_ids, name="predictions", item_id=lambda item: item.id
        )
        if judge_bundle:
            judge_scores = _select_recorded(
                judge_bundle.scores,
                selected_ids,
                name="judge scores",
                item_id=lambda item: item.id,
            )
        else:
            judge_scores = None
    else:
        judge_scores = judge_bundle.scores if judge_bundle else None
    report = score_offline(
        references,
        predictions,
        judge_scores=judge_scores,
        recall_at=args.recall_at,
    )
    if judge_bundle:
        report["native_metrics"]["judge"] = dict(judge_bundle.metadata)
    envelope = result_envelope(
        benchmark="FinDER",
        metrics=report,
        cases_path=args.references,
        manifest_path=args.manifest,
        model=args.model,
        model_revision=args.model_revision,
        mode="offline recorded predictions and judgments" if judge_bundle else "offline diagnostics",
        native_metrics_computed=judge_bundle is not None,
        retrieval_depth=max(args.recall_at),
        corpus_revision=args.corpus_revision,
        corpus_sha256=args.corpus_sha256.lower(),
    )
    print(json.dumps(envelope, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
