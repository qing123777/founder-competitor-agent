"""Offline, deterministic scoring for the pricing-agent golden set.

The scorer deliberately has no model or network dependency.  A run first writes predictions as JSONL; this
module compares them with team-confirmed answers and reports the measures in ``docs/problem-statement.md``.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Protocol, Self

LABELS = ("verified", "company-claimed", "outdated", "conflicting", "unknown")
TRAP_KINDS = (
    "unsupported_quote",
    "made_up_quote",
    "price_in_image",
    "official_pages_disagree",
    "archived_old_price",
)


def _strings(value: object, name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{name} must be a list of strings")
    return tuple(value)


def _decimals(value: object, name: str) -> dict[str, Decimal]:
    if value is None:
        return {}
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ValueError(f"{name} must be an object whose values are decimal numbers")
    try:
        return {key: Decimal(str(number)) for key, number in value.items()}
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must contain decimal numbers") from exc


def _optional_string(raw: Mapping[str, object], name: str) -> str | None:
    value = raw.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True)
class GoldenCase:
    """One expected result.

    ``fixture`` cases are synthetic trap pages.  ``real_saved_page`` cases are accepted only when a team
    member is named in ``confirmed_by``; this prevents an AI-drafted answer silently becoming ground truth.
    Source and price IDs are stable, human-readable identifiers chosen by the dataset author.
    """

    id: str
    expected_label: str
    page_kind: str = "fixture"
    confirmed_by: str | None = None
    trap_kind: str | None = None
    evaluator_should_reject: bool = False
    relevant_source_ids: tuple[str, ...] = ()
    supporting_source_ids: tuple[str, ...] = ()
    allowed_price_ids: tuple[str, ...] = ()
    expected_unit_prices: Mapping[str, Decimal] = field(default_factory=dict)
    product_description: str | None = None
    competitor_name: str | None = None
    pricing_url: str | None = None
    target_company: str | None = None
    target_plan: str | None = None
    target_kind: str | None = None
    target_billing: str | None = None
    target_inclusion: str | None = None
    target_source_url: str | None = None

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("id must not be empty")
        if self.expected_label not in LABELS:
            raise ValueError(f"expected_label must be one of {', '.join(LABELS)}")
        if self.page_kind not in ("fixture", "real_saved_page"):
            raise ValueError("page_kind must be fixture or real_saved_page")
        if self.page_kind == "real_saved_page" and not (self.confirmed_by or "").strip():
            raise ValueError("a real_saved_page case must name a team member in confirmed_by")
        if self.trap_kind is not None and self.trap_kind not in TRAP_KINDS:
            raise ValueError(f"trap_kind must be one of {', '.join(TRAP_KINDS)}")
        if self.target_billing is not None and self.target_billing not in ("monthly", "annual", "one-off"):
            raise ValueError("target_billing must be monthly, annual or one-off")

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        return cls(
            id=str(raw.get("id", "")),
            expected_label=str(raw.get("expected_label", "")),
            page_kind=str(raw.get("page_kind", "fixture")),
            confirmed_by=str(raw["confirmed_by"]) if raw.get("confirmed_by") is not None else None,
            trap_kind=str(raw["trap_kind"]) if raw.get("trap_kind") is not None else None,
            evaluator_should_reject=bool(raw.get("evaluator_should_reject", False)),
            relevant_source_ids=_strings(raw.get("relevant_source_ids"), "relevant_source_ids"),
            supporting_source_ids=_strings(raw.get("supporting_source_ids"), "supporting_source_ids"),
            allowed_price_ids=_strings(raw.get("allowed_price_ids"), "allowed_price_ids"),
            expected_unit_prices=_decimals(raw.get("expected_unit_prices"), "expected_unit_prices"),
            product_description=_optional_string(raw, "product_description"),
            competitor_name=_optional_string(raw, "competitor_name"),
            pricing_url=_optional_string(raw, "pricing_url"),
            target_company=_optional_string(raw, "target_company"),
            target_plan=_optional_string(raw, "target_plan"),
            target_kind=_optional_string(raw, "target_kind"),
            target_billing=_optional_string(raw, "target_billing"),
            target_inclusion=_optional_string(raw, "target_inclusion"),
            target_source_url=_optional_string(raw, "target_source_url"),
        )


@dataclass(frozen=True)
class Prediction:
    """One offline run's result for a golden case."""

    id: str
    predicted_label: str
    retrieved_source_ids: tuple[str, ...] = ()
    cited_source_ids: tuple[str, ...] = ()
    evaluator_rejected: bool = False
    reported_price_ids: tuple[str, ...] = ()
    unit_prices: Mapping[str, Decimal] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.predicted_label not in LABELS:
            raise ValueError(f"predicted_label must be one of {', '.join(LABELS)}")

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        return cls(
            id=str(raw.get("id", "")),
            predicted_label=str(raw.get("predicted_label", "")),
            retrieved_source_ids=_strings(raw.get("retrieved_source_ids"), "retrieved_source_ids"),
            cited_source_ids=_strings(raw.get("cited_source_ids"), "cited_source_ids"),
            evaluator_rejected=bool(raw.get("evaluator_rejected", False)),
            reported_price_ids=_strings(raw.get("reported_price_ids"), "reported_price_ids"),
            unit_prices=_decimals(raw.get("unit_prices"), "unit_prices"),
        )


class PredictionAdapter(Protocol):
    """Boundary between the offline scorer and a system that produces one result per case.

    A future Hermes adapter may call a configured model while reading saved pages.  The checked-in baseline
    uses recorded predictions, so it is completely offline and repeatable.
    """

    def run(self, cases: Sequence[GoldenCase]) -> Sequence[Prediction]: ...


@dataclass(frozen=True)
class RecordedPredictionAdapter:
    """Replay reviewed predictions without a model, network, database or live page."""

    predictions: Sequence[Prediction]

    def run(self, cases: Sequence[GoldenCase]) -> Sequence[Prediction]:
        # ``score`` checks exact IDs. Touch each case here so this adapter is a true case runner rather than
        # a report loader that could silently skip a fixture.
        by_id: dict[str, list[Prediction]] = {}
        for prediction in self.predictions:
            by_id.setdefault(prediction.id, []).append(prediction)
        ordered = [prediction for case in cases for prediction in by_id.get(case.id, [])]
        expected_ids = {case.id for case in cases}
        return ordered + [prediction for prediction in self.predictions if prediction.id not in expected_ids]


def load_cases[T](path: Path, parse: Callable[[Mapping[str, object]], T]) -> list[T]:
    """Read JSONL with line-numbered errors and refuse duplicate IDs."""
    out: list[T] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            if not isinstance(raw, dict):
                raise ValueError("case must be a JSON object")
            case_id = str(raw.get("id", ""))
            if case_id in seen:
                raise ValueError(f"duplicate id {case_id}")
            seen.add(case_id)
            out.append(parse(raw))
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"{path}: line {number}: {exc}") from exc
    if not out:
        raise ValueError(f"{path}: no cases")
    return out


def _ratio(numerator: int | float, denominator: int | float) -> float:
    return numerator / denominator if denominator else 0.0


def _labels(gold: Sequence[GoldenCase], predictions: Mapping[str, Prediction]) -> dict[str, Any]:
    report: dict[str, Any] = {}
    for label in LABELS:
        tp = sum(g.expected_label == label and predictions[g.id].predicted_label == label for g in gold)
        fp = sum(g.expected_label != label and predictions[g.id].predicted_label == label for g in gold)
        fn = sum(g.expected_label == label and predictions[g.id].predicted_label != label for g in gold)
        precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
        f1 = _ratio(2 * precision * recall, precision + recall)
        report[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp + fn,
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }
    return report


def score(
    gold: Sequence[GoldenCase], predictions: Sequence[Prediction], *, recall_at: Iterable[int] = (1, 3, 5)
) -> dict[str, Any]:
    """Score a complete prediction file.  Missing or extra cases are errors, never silently skipped."""
    by_id = {prediction.id: prediction for prediction in predictions}
    if len(by_id) != len(predictions):
        raise ValueError("prediction ids must be unique")
    expected = {case.id for case in gold}
    actual = set(by_id)
    if missing := sorted(expected - actual):
        raise ValueError(f"missing predictions: {', '.join(missing)}")
    if extra := sorted(actual - expected):
        raise ValueError(f"unexpected predictions: {', '.join(extra)}")

    label_report = _labels(gold, by_id)
    retrieval_cases = [case for case in gold if case.relevant_source_ids]
    retrieval: dict[str, float] = {}
    for k in recall_at:
        if k < 1:
            raise ValueError("recall_at values must be positive")
        recalls = []
        for case in retrieval_cases:
            retrieved = set(by_id[case.id].retrieved_source_ids[:k])
            relevant_found = len(retrieved.intersection(case.relevant_source_ids))
            recalls.append(relevant_found / len(case.relevant_source_ids))
        retrieval[str(k)] = sum(recalls) / len(recalls) if recalls else 0.0

    supported_citations = citation_total = 0
    for case in gold:
        citations = by_id[case.id].cited_source_ids
        citation_total += len(citations)
        supported_citations += sum(source in case.supporting_source_ids for source in citations)

    evaluator_cases = [case for case in gold if case.evaluator_should_reject]
    clean_cases = [case for case in gold if not case.evaluator_should_reject]
    traps_caught = sum(by_id[case.id].evaluator_rejected for case in evaluator_cases)
    false_rejections = sum(by_id[case.id].evaluator_rejected for case in clean_cases)

    fabricated_by_case: dict[str, list[str]] = {}
    for case in gold:
        fabricated = sorted(set(by_id[case.id].reported_price_ids) - set(case.allowed_price_ids))
        if fabricated:
            fabricated_by_case[case.id] = fabricated

    correct_units = total_units = 0
    for case in gold:
        for unit_id, expected_value in case.expected_unit_prices.items():
            total_units += 1
            correct_units += by_id[case.id].unit_prices.get(unit_id) == expected_value

    return {
        "case_count": len(gold),
        "labels": label_report,
        "macro_f1": sum(label_report[label]["f1"] for label in LABELS) / len(LABELS),
        "retrieval_recall_at": retrieval,
        "citations": {
            "supported": supported_citations,
            "total": citation_total,
            "precision": _ratio(supported_citations, citation_total),
        },
        "evaluator": {
            "planted_traps": len(evaluator_cases),
            "traps_caught": traps_caught,
            "trap_recall": _ratio(traps_caught, len(evaluator_cases)),
            "clean_claims": len(clean_cases),
            "false_rejections": false_rejections,
            "false_rejection_rate": _ratio(false_rejections, len(clean_cases)),
        },
        "fabricated_prices": {
            "count": sum(len(prices) for prices in fabricated_by_case.values()),
            "cases": sorted(fabricated_by_case),
        },
        "unit_prices": {
            "correct": correct_units,
            "total": total_units,
            "exact_match": _ratio(correct_units, total_units),
        },
    }


def run_cases(
    gold: Sequence[GoldenCase], adapter: PredictionAdapter, *, recall_at: Iterable[int] = (1, 3, 5)
) -> dict[str, Any]:
    """Execute every case through an adapter, then score the complete result."""
    return score(gold, adapter.run(gold), recall_at=recall_at)
