"""Generate or check the reproducible 20-row knowledge-base audit worksheet."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.knowledge_audit import (
    SAMPLE_SEED,
    prepare_audit,
    render_worksheet,
    validate_prepared_audit,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEED = ROOT / "data" / "knowledge_base" / "seed.json"
DEFAULT_JSON = ROOT / "evaluation" / "knowledge_base" / "audit-20.json"
DEFAULT_WORKSHEET = ROOT / "docs" / "submission" / "knowledge-base-audit.md"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=Path, default=DEFAULT_SEED)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--worksheet-output", type=Path, default=DEFAULT_WORKSHEET)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--sample-seed", default=SAMPLE_SEED)
    parser.add_argument("--check", action="store_true", help="fail if checked-in outputs need regeneration")
    args = parser.parse_args(argv)

    seed = json.loads(args.seed.read_text(encoding="utf-8"))
    audit = prepare_audit(seed, count=args.count, sample_seed=args.sample_seed)
    validate_prepared_audit(audit)
    json_text = json.dumps(audit, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    markdown = render_worksheet(audit)
    if args.check:
        stale = []
        for path, expected in ((args.json_output, json_text), (args.worksheet_output, markdown)):
            if not path.exists() or path.read_text(encoding="utf-8") != expected:
                stale.append(str(path))
        if stale:
            parser.error("regenerate: " + ", ".join(stale))
        print(f"Audit preparation is current: {args.count} unreviewed rows")
        return
    for path, text in ((args.json_output, json_text), (args.worksheet_output, markdown)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"Prepared {args.count} unreviewed rows; a team member must complete every verdict")


if __name__ == "__main__":
    main()
