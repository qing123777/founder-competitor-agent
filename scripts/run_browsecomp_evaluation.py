"""Run a reduced BrowseComp-Plus manifest against a prepared fixed-corpus index."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.benchmark_llm import HostedJSONModel
from pricing_agent.browsecomp_evaluation import BrowseCompSystemAdapter, load_cases, write_predictions
from pricing_agent.browsecomp_runner import LLMBrowseCompAgent, SQLiteFTSCorpus
from pricing_agent.provider_config import llm_chain_from_env


def _select_manifest(cases_path: Path, manifest_path: Path):
    cases = load_cases(cases_path)
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    ids = raw.get("selection", {}).get("query_ids") if isinstance(raw, dict) else None
    if not isinstance(ids, list) or not ids or not all(isinstance(item, str) for item in ids):
        raise ValueError("manifest selection.query_ids must be a non-empty list of strings")
    if len(set(ids)) != len(ids):
        raise ValueError("manifest query IDs must be unique")
    by_id = {case.id: case for case in cases}
    if missing := [item for item in ids if item not in by_id]:
        raise ValueError("manifest contains unknown query IDs: " + ", ".join(missing))
    return [by_id[item] for item in ids]


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("corpus", type=Path, help="SQLite index from prepare_browsecomp_corpus.py")
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-turns", type=int, default=8)
    parser.add_argument("--max-calls", type=int, default=80)
    args = parser.parse_args(argv)
    cases = _select_manifest(args.cases, args.manifest)
    required_ceiling = len(cases) * args.max_turns
    if required_ceiling > args.max_calls:
        parser.error(f"{len(cases)} cases may need {required_ceiling} calls; --max-calls is {args.max_calls}")
    metadata = args.output.with_suffix(args.output.suffix + ".meta.json")
    if metadata.exists():
        raise FileExistsError(f"refusing to overwrite {metadata}")

    model = HostedJSONModel(llm_chain_from_env(os.environ), max_requests=args.max_calls)
    corpus = SQLiteFTSCorpus(args.corpus)
    try:
        predictions = BrowseCompSystemAdapter(
            corpus, LLMBrowseCompAgent(model, max_turns=args.max_turns)
        ).run(cases)
    finally:
        corpus.close()
    write_predictions(args.output, predictions)
    metadata.write_text(
        json.dumps(
            {
                "benchmark": "BrowseComp-Plus",
                "case_count": len(cases),
                "max_turns_per_case": args.max_turns,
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
