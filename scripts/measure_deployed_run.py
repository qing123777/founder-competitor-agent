"""Measure one deployed pricing search/evaluator run without bypassing the public workflow."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from pricing_agent.evaluation_http import HttpRunAPI
from pricing_agent.performance_http import DeployedRunProfiler


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--product-description", required=True)
    parser.add_argument(
        "--pricing-url", required=True, help="a competitor page already chosen by the founder"
    )
    parser.add_argument("--output", type=Path, required=True, help="new JSON report; never overwritten")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    parser.add_argument("--timeout-seconds", type=float, default=900.0)
    parser.add_argument(
        "--http-timeout-seconds",
        type=float,
        default=120.0,
        help="timeout for each HTTP request, including a sleeping free-tier deployment",
    )
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error(f"refusing to overwrite {args.output}")

    profile = DeployedRunProfiler(
        HttpRunAPI(args.base_url, timeout_seconds=args.http_timeout_seconds),
        poll_seconds=args.poll_seconds,
        timeout_seconds=args.timeout_seconds,
    ).run(product_description=args.product_description, pricing_url=args.pricing_url)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(profile.as_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"Run {profile.run_id}: {profile.status} in {profile.wall_seconds:.1f}s; "
        f"first claim at {profile.first_claim_seconds:.1f}s"
        if profile.first_claim_seconds is not None
        else f"Run {profile.run_id}: {profile.status} in {profile.wall_seconds:.1f}s; no claims"
    )
    if profile.status != "done":
        raise SystemExit(f"Run ended with status {profile.status}: {profile.error or 'no error detail'}")


if __name__ == "__main__":
    main()
