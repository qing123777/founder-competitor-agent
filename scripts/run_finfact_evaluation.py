"""Run the reduced Fin-Fact manifest through configured free model providers."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pricing_agent.benchmark_llm import HostedJSONModel
from pricing_agent.finfact_evaluation import (
    FinFactDecision,
    FinFactInput,
    FinFactSystemAdapter,
    FinFactTextVerifier,
    load_references,
    select_manifest,
    write_predictions,
)
from pricing_agent.finfact_runner import VARIANTS, LLMFinFactVerifier, MajorityVerifier
from pricing_agent.provider_config import llm_chain_from_env


@dataclass
class SavedProgress:
    """Answer each case once: replay answers already saved, append each new one as soon as it is made.

    A budget stop or crash then keeps every finished answer, and rerunning the same command resumes
    (2026-12-17: a run stopped at call 57 of 57 and lost all 45 answers, which were written only at the end).
    """

    inner: FinFactTextVerifier
    path: Path
    saved: dict[str, str]

    def verify(self, case: FinFactInput) -> FinFactDecision:
        if case.id in self.saved:
            return FinFactDecision(self.saved[case.id])
        decision = self.inner.verify(case)
        with self.path.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"case_id": case.id, "label": decision.label}) + "\n")
        self.saved[case.id] = decision.label
        return decision


def load_progress(path: Path) -> dict[str, str]:
    """Labels already saved by an earlier, interrupted run of the same command."""
    if not path.exists():
        return {}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {row["case_id"]: row["label"] for row in rows}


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
    parser.add_argument(
        "--variant", choices=VARIANTS, default="strict", help="verifier prompt and quote check"
    )
    parser.add_argument(
        "--primary",
        default=None,
        help="provider name to try first (e.g. Groq); the rest of the chain keeps its order",
    )
    parser.add_argument("--samples", type=int, default=1, help="majority of this many samples per case")
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="sampling temperature; default 0, or 0.7 with --samples",
    )
    args = parser.parse_args(argv)
    if args.samples < 1:
        parser.error("--samples must be at least 1")
    temperature = args.temperature if args.temperature is not None else (0.7 if args.samples > 1 else 0.0)

    cases = select_manifest(load_references(args.references), args.manifest)
    partial = args.output.with_suffix(args.output.suffix + ".partial.jsonl")
    saved = load_progress(partial)
    resumed = sum(case.evidence_mode == "text" and case.id in saved for case in cases)
    text_cases = sum(case.evidence_mode == "text" and case.id not in saved for case in cases)
    if args.max_calls is None:
        # Each fallback to the next provider is a request too: with exactly one request per case, a single
        # unparseable reply exhausted the budget and stopped the whole run (2026-12-17).
        needed = text_cases * args.samples
        args.max_calls = needed + max(3, -(-needed // 4))
    if text_cases * args.samples > args.max_calls:
        parser.error(f"manifest needs {text_cases} model calls but --max-calls is {args.max_calls}")
    metadata = args.output.with_suffix(args.output.suffix + ".meta.json")
    if metadata.exists():
        raise FileExistsError(f"refusing to overwrite {metadata}")

    chain = list(llm_chain_from_env(os.environ))
    if args.primary:
        first = [p for p in chain if p.name.casefold() == args.primary.casefold()]
        if not first:
            parser.error(f"no configured provider named {args.primary}")
        chain = first + [p for p in chain if p not in first]
    model = HostedJSONModel(chain, max_requests=args.max_calls, temperature=temperature)
    verifier: FinFactTextVerifier = LLMFinFactVerifier(model, args.variant)
    if args.samples > 1:
        verifier = MajorityVerifier(LLMFinFactVerifier(model, args.variant), args.samples)
    progress = SavedProgress(verifier, partial, saved)
    predictions = FinFactSystemAdapter(progress).run(cases)
    write_predictions(args.output, predictions)
    metadata.write_text(
        json.dumps(
            {
                "benchmark": "Fin-Fact",
                "case_count": len(cases),
                "text_case_count": text_cases + resumed,
                "resumed_from_saved_progress": resumed,
                "model_requests": model.requests,
                "models_used": list(dict.fromkeys(model.models_used)),
                "manifest": str(args.manifest),
                "variant": args.variant,
                "primary": args.primary,
                "samples": args.samples,
                "temperature": temperature,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(predictions)} predictions after {model.requests} model requests")


if __name__ == "__main__":
    main()
