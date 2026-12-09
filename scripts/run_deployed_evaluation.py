"""Generate golden-set predictions through a deployed app's public API."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.evaluation import GoldenCase, load_cases
from pricing_agent.evaluation_http import HttpPredictionAdapter, HttpRunAPI, prediction_dict


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path, help="confirmed golden cases in JSONL")
    parser.add_argument("output", type=Path, help="new predictions JSONL (must not already exist)")
    parser.add_argument("--base-url", required=True, help="deployed app, for example https://host.example")
    parser.add_argument(
        "--max-runs",
        type=int,
        default=3,
        help="hard stop before sending any run; the public demo's limit is 3",
    )
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    parser.add_argument("--case-timeout-seconds", type=float, default=900)
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error(f"refusing to overwrite {args.output}")

    adapter = HttpPredictionAdapter(
        HttpRunAPI(args.base_url),
        max_runs=args.max_runs,
        poll_seconds=args.poll_seconds,
        case_timeout_seconds=args.case_timeout_seconds,
    )
    predictions = adapter.run(load_cases(args.gold, GoldenCase.from_dict))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "".join(json.dumps(prediction_dict(prediction), sort_keys=True) + "\n" for prediction in predictions),
        encoding="utf-8",
    )
    print(f"Wrote {len(predictions)} predictions to {args.output}")


if __name__ == "__main__":
    main()
