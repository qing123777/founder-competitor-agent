"""Run the reduced Fin-Fact manifest through configured free model providers."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.benchmark_llm import HostedJSONModel
from pricing_agent.finfact_evaluation import (
    FinFactSystemAdapter,
    load_references,
    select_manifest,
    write_predictions,
)
from pricing_agent.finfact_runner import LLMFinFactVerifier
from pricing_agent.provider_config import llm_chain_from_env


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references", type=Path, help="pinned upstream finfact.json")
    parser.add_argument("manifest", type=Path, help="IDs-only reduced manifest")
    parser.add_argument("output", type=Path, help="new predictions JSON path")
    parser.add_argument(
        "--max-calls",
        type=int,
        default=None,
        help="HTTP request ceiling; default: one per text case plus room for fallback attempts",
    )
    args = parser.parse_args(argv)

    cases = select_manifest(load_references(args.references), args.manifest)
    text_cases = sum(case.evidence_mode == "text" for case in cases)
    if args.max_calls is None:
        # Each fallback to the next provider is a request too: with exactly one request per case, a single
        # unparseable reply exhausted the budget and stopped the whole run (2026-12-17).
        args.max_calls = text_cases + max(3, -(-text_cases // 4))
    if text_cases > args.max_calls:
        parser.error(f"manifest needs {text_cases} model calls but --max-calls is {args.max_calls}")
    metadata = args.output.with_suffix(args.output.suffix + ".meta.json")
    if metadata.exists():
        raise FileExistsError(f"refusing to overwrite {metadata}")

    model = HostedJSONModel(llm_chain_from_env(os.environ), max_requests=args.max_calls)
    predictions = FinFactSystemAdapter(LLMFinFactVerifier(model)).run(cases)
    write_predictions(args.output, predictions)
    metadata.write_text(
        json.dumps(
            {
                "benchmark": "Fin-Fact",
                "case_count": len(cases),
                "text_case_count": text_cases,
                "model_requests": model.requests,
                "models_used": list(dict.fromkeys(model.models_used)),
                "manifest": str(args.manifest),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(predictions)} predictions after {model.requests} model requests")


if __name__ == "__main__":
    main()
