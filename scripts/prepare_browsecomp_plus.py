"""Prepare a deterministic BrowseComp-Plus diagnostic manifest from a local decrypted file."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.browsecomp_evaluation import SUBSET_SEED, deterministic_subset, load_cases

SOURCE_REVISION = "144cff8e35b5eaef7e526346aa60774a9deb941f"
CORPUS_REVISION = "b27b02bc3e45511b8b82a13e6f90ce761df726f6"
DEFAULT_COUNT = 20


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(source: Path, count: int, seed: str) -> dict[str, object]:
    selected = deterministic_subset(load_cases(source), count=count, seed=seed)
    return {
        "benchmark": "BrowseComp-Plus",
        "scope": "deterministic local diagnostic subset; not an official benchmark run",
        "source": {
            "dataset": "Tevatron/browsecomp-plus",
            "revision": SOURCE_REVISION,
            "local_file": source.name,
            "local_sha256": file_sha256(source),
        },
        "fixed_corpus": {
            "dataset": "Tevatron/browsecomp-plus-corpus",
            "revision": CORPUS_REVISION,
            "downloaded_by_this_script": False,
        },
        "selection": {"seed": seed, "case_count": len(selected), "query_ids": [case.id for case in selected]},
        "gold_fields_in_manifest": False,
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Build a small BrowseComp-Plus manifest from an explicitly supplied local JSON/JSONL file"
    )
    parser.add_argument("--source", required=True, type=Path, help="local decrypted query JSON or JSONL")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", default=SUBSET_SEED)
    parser.add_argument(
        "--check", action="store_true", help="fail unless the existing manifest is reproducible"
    )
    args = parser.parse_args(argv)

    expected = json.dumps(build_manifest(args.source, args.count, args.seed), indent=2) + "\n"
    if args.check:
        if not args.manifest.exists() or args.manifest.read_text(encoding="utf-8") != expected:
            raise SystemExit("manifest is missing or does not match the pinned deterministic selection")
        print(f"Verified {args.manifest}")
        return
    if args.manifest.exists():
        raise FileExistsError(f"refusing to overwrite {args.manifest}")
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(expected, encoding="utf-8")
    print(f"Wrote {args.count}-case local diagnostic manifest to {args.manifest}")


if __name__ == "__main__":
    main()
