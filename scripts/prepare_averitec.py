"""Download the pinned AVeriTeC dev split and reproduce its balanced 100-case manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import urllib.request
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.averitec import SUBSET_SEED, load_references, stratified_subset

SOURCE_REVISION = "7c62d1ec8df3fb560d6efe2b85fa191135636f81"
DEV_URL = f"https://raw.githubusercontent.com/MichSchli/AVeriTeC/{SOURCE_REVISION}/data/dev.json"
DEV_SHA256 = "499793726b4a5406780928a3d9dedc48d6dd53de778f22437d129cacdb08e300"
DEV_CASES = 500
CORPUS_REVISION = "2ca9dee23a2a6fa64c5bd918e0cd28ed0aa09031"
CORPUS_SHA256 = "021e258cd6fb5fe6d627a4667d663e95c184c966939c15124df9206142fc2212"
SUBSET_PER_VERDICT = 25


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def acquire_references(path: Path) -> None:
    """Keep a verified local copy of the official pinned development JSON."""
    if path.exists():
        actual = file_sha256(path)
        if actual != DEV_SHA256:
            raise ValueError(f"{path}: SHA-256 {actual} does not match pinned {DEV_SHA256}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    request = urllib.request.Request(DEV_URL, headers={"User-Agent": "founder-competitor-agent-eval"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as target:
            shutil.copyfileobj(response, target)
        actual = file_sha256(temporary)
        if actual != DEV_SHA256:
            raise ValueError(f"downloaded SHA-256 {actual} does not match pinned {DEV_SHA256}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def build_manifest(references: Path) -> dict[str, object]:
    cases = load_references(references)
    if len(cases) != DEV_CASES:
        raise ValueError(f"{references}: expected {DEV_CASES} cases, found {len(cases)}")
    selected = stratified_subset(cases, per_verdict=SUBSET_PER_VERDICT)
    return {
        "benchmark": "AVeriTeC",
        "split": "dev",
        "source_revision": SOURCE_REVISION,
        "source_sha256": DEV_SHA256,
        "fixed_corpus": {
            "revision": CORPUS_REVISION,
            "sha256": CORPUS_SHA256,
        },
        "selection": {
            "strategy": (
                f"{SUBSET_PER_VERDICT} cases per native verdict, ordered by SHA-256(seed + NUL + claim_id)"
            ),
            "seed": SUBSET_SEED,
            "case_count": len(selected),
            "strata": {verdict: SUBSET_PER_VERDICT for verdict in sorted({case.label for case in selected})},
        },
        "cases": [{"claim_id": case.id} for case in selected],
        "gold_fields_in_manifest": False,
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--references",
        type=Path,
        default=Path("evaluation/external/averitec-dev.json"),
        help="git-ignored path for the official pinned dev JSON",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("evaluation/averitec/dev-100-manifest.json"),
        help="checked-in deterministic subset manifest",
    )
    parser.add_argument(
        "--check", action="store_true", help="verify the existing manifest instead of writing"
    )
    args = parser.parse_args(argv)

    acquire_references(args.references)
    expected = json.dumps(build_manifest(args.references), indent=2) + "\n"
    if args.check:
        if not args.manifest.exists() or args.manifest.read_text(encoding="utf-8") != expected:
            parser.error(f"{args.manifest} is missing or does not match the pinned development split")
        print(f"Verified {args.manifest} and {args.references}")
        return
    if args.manifest.exists():
        parser.error(f"refusing to overwrite {args.manifest}; use --check or remove it explicitly")
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(expected, encoding="utf-8")
    print(f"Wrote {args.manifest}")


if __name__ == "__main__":
    main()
