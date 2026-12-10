"""Validate the unconfirmed pricing queue and write a metadata-only URL audit and review packet."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.pricing_review import (
    audit_cases,
    audit_document,
    load_draft_cases,
    manifest_sha256,
    review_packet,
)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("evaluation/drafts/real_case_manifest.jsonl"))
    parser.add_argument("--audit-output", type=Path, default=Path("evaluation/drafts/url_audit.json"))
    parser.add_argument("--packet-output", type=Path, default=Path("evaluation/drafts/review_packet.md"))
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument(
        "--reuse-audit",
        action="store_true",
        help="regenerate the packet from the checked-in URL audit without making network requests",
    )
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error("--workers must be positive")

    cases = load_draft_cases(args.manifest)
    if args.reuse_audit:
        audit = json.loads(args.audit_output.read_text(encoding="utf-8"))
        if audit.get("manifest_sha256") != manifest_sha256(args.manifest):
            parser.error("checked-in URL audit does not match the manifest")
        results = audit["results"]
    else:
        results = audit_cases(cases, workers=args.workers)
        audit = audit_document(args.manifest, cases, results)
    args.audit_output.parent.mkdir(parents=True, exist_ok=True)
    args.packet_output.parent.mkdir(parents=True, exist_ok=True)
    if not args.reuse_audit:
        args.audit_output.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.packet_output.write_text(review_packet(cases, results).rstrip() + "\n", encoding="utf-8")
    print(f"Validated {len(cases)} unconfirmed cases; states: {audit['state_counts']}")


if __name__ == "__main__":
    main()
