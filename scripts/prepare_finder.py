"""Prepare a deterministic FinDER manifest from a user-supplied local export."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.finder_evaluation import DEFAULT_SUBSET_SIZE, SUBSET_SEED, load_cases, stratified_subset

SOURCE_REVISION = "08542df332e2c92ade852db88d9ab2cc581b2e87"
SOURCE_PARQUET_SHA256 = "213395beb38a075dcc7b23f8e213ccbd2768df0f5c615479c33e10ce8cc267f1"
SOURCE_CASES = 5703


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(dataset: Path, *, sample_size: int = DEFAULT_SUBSET_SIZE) -> dict[str, object]:
    cases = load_cases(dataset)
    if len(cases) != SOURCE_CASES:
        raise ValueError(f"{dataset}: expected {SOURCE_CASES} cases, found {len(cases)}")
    selected = stratified_subset(cases, sample_size=sample_size)
    strata = Counter(
        (case.category, "quantitative" if case.reasoning else "qualitative") for case in selected
    )
    return {
        "benchmark": "FinDER",
        "split": "train (evaluation subset; FinDER publishes no held-out split)",
        "source_revision": SOURCE_REVISION,
        "source_parquet_sha256": SOURCE_PARQUET_SHA256,
        "local_export_sha256": file_sha256(dataset),
        "selection": {
            "strategy": "proportional category x reasoning strata, then SHA-256(seed + NUL + _id)",
            "seed": SUBSET_SEED,
            "case_count": len(selected),
            "strata": {
                f"{category} / {reasoning}": count
                for (category, reasoning), count in sorted(strata.items())
            },
        },
        "cases": [{"_id": case.id} for case in selected],
        "gold_fields_in_manifest": False,
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True, help="local official JSON or JSONL export")
    parser.add_argument("--manifest", type=Path, default=Path("evaluation/finder/train-570-manifest.json"))
    parser.add_argument("--sample-size", type=int, default=DEFAULT_SUBSET_SIZE)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if not args.dataset.exists():
        parser.error(
            "dataset is missing; obtain it from the FinDER maintainers/Hugging Face and pass a local "
            "JSON or JSONL export (this command never downloads data)"
        )
    expected = json.dumps(build_manifest(args.dataset, sample_size=args.sample_size), indent=2) + "\n"
    if args.check:
        if not args.manifest.exists() or args.manifest.read_text(encoding="utf-8") != expected:
            parser.error(f"{args.manifest} is missing or does not match this local export")
        print(f"Verified {args.manifest}")
        return
    if args.manifest.exists():
        parser.error(f"refusing to overwrite {args.manifest}; use --check or remove it explicitly")
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(expected, encoding="utf-8")
    print(f"Wrote {args.manifest}")


if __name__ == "__main__":
    main()
