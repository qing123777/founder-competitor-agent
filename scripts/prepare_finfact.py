"""Validate an explicitly supplied Fin-Fact snapshot and create its deterministic manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.finfact_evaluation import FinFactCase, build_manifest, load_references

SOURCE_REVISION = "b30387813734d4b461e6fcdd576feb819cc0bcbd"
SOURCE_SHA256 = "5e36d32a0e0149f5d86b1f81ab6fd85144136cb7975374364060f8fcf43629fd"
SOURCE_CASES = 3369


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_dataset(path: Path) -> list[FinFactCase]:
    if not path.is_file():
        raise ValueError(f"{path}: supply the pinned finfact.json explicitly; it is never downloaded")
    actual_sha = file_sha256(path)
    if actual_sha != SOURCE_SHA256:
        raise ValueError(f"{path}: SHA-256 {actual_sha} does not match pinned {SOURCE_SHA256}")
    cases = load_references(path)
    if len(cases) != SOURCE_CASES:
        raise ValueError(f"{path}: expected {SOURCE_CASES} cases, found {len(cases)}")
    return cases


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        required=True,
        type=Path,
        help="explicit path to the pinned upstream finfact.json (no download is performed)",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("evaluation/finfact/text-69-manifest.json"),
    )
    parser.add_argument("--per-label", type=int, default=20, help="text cases selected per native label")
    parser.add_argument("--image-only", type=int, default=4, help="image-only abstention probes")
    parser.add_argument("--unavailable", type=int, default=5, help="no-evidence abstention probes")
    parser.add_argument(
        "--skip-per-label",
        type=int,
        default=0,
        help="pass over this many text cases per label first, e.g. those of a development manifest",
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    expected = (
        json.dumps(
            build_manifest(
                validate_dataset(args.dataset),
                source_sha256=SOURCE_SHA256,
                source_revision=SOURCE_REVISION,
                per_label=args.per_label,
                image_only=args.image_only,
                unavailable=args.unavailable,
                skip_per_label=args.skip_per_label,
            ),
            indent=2,
        )
        + "\n"
    )
    if args.check:
        if not args.manifest.is_file() or args.manifest.read_text(encoding="utf-8") != expected:
            parser.error(f"{args.manifest} is missing or does not match the pinned snapshot")
        print(f"Verified {args.manifest} against {args.dataset}")
        return
    if args.manifest.exists():
        parser.error(f"refusing to overwrite {args.manifest}; use --check or remove it explicitly")
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(expected, encoding="utf-8")
    print(f"Wrote {args.manifest}")


if __name__ == "__main__":
    main()
