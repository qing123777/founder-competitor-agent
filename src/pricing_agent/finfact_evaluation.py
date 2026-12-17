"""Offline, evidence-conditioned diagnostics for the Fin-Fact dataset.

Native labels are scored only where textual evidence exists. Image-only and no-evidence cases must be
answered with ``abstain`` and are reported separately; this module never fetches or interprets images.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol, Self

NATIVE_LABELS = ("true", "false", "NEI")
ABSTAIN = "abstain"
PREDICTION_LABELS = (*NATIVE_LABELS, ABSTAIN)
EvidenceMode = Literal["text", "image_only", "unavailable"]
SUBSET_SEED = "finfact-text-verification-v1"


def _required_text(raw: Mapping[str, object], name: str) -> str:
    value = raw.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _case_id(raw: Mapping[str, object]) -> str:
    """Derive an order-independent ID because the native JSON has no ID field."""
    claim = _required_text(raw, "claim")
    url = _required_text(raw, "url")
    digest = hashlib.sha256(f"{url}\0{claim}".encode()).hexdigest()[:20]
    return f"finfact-{digest}"


@dataclass(frozen=True)
class EvidenceSnippet:
    sentence: str
    hrefs: tuple[str, ...]

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        hrefs = raw.get("hrefs", [])
        if hrefs is None:
            hrefs = []
        if not isinstance(hrefs, list) or not all(isinstance(item, str) or item is None for item in hrefs):
            raise ValueError("evidence hrefs must be a list of strings or nulls")
        return cls(
            sentence=_required_text(raw, "sentence"),
            hrefs=tuple(item.strip() for item in hrefs if isinstance(item, str) and item.strip()),
        )


def _evidence(raw: Mapping[str, object]) -> tuple[EvidenceSnippet, ...]:
    value = raw.get("evidence", [])
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError("evidence must be a list of objects")
    usable: list[EvidenceSnippet] = []
    for item in value:
        sentence = item.get("sentence")
        if sentence is None or (isinstance(sentence, str) and not sentence.strip()):
            continue
        if not isinstance(sentence, str):
            raise ValueError("evidence sentence must be a string")
        usable.append(EvidenceSnippet.from_dict(item))
    return tuple(usable)


def _image_count(raw: Mapping[str, object]) -> int:
    value = raw.get("image_data", [])
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError("image_data must be a list of objects")
    return len(value)


@dataclass(frozen=True)
class FinFactCase:
    """One reference case, excluding gold rationales and digest summaries."""

    id: str
    claim: str
    label: str
    evidence: tuple[EvidenceSnippet, ...]
    evidence_mode: EvidenceMode

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        label = _required_text(raw, "label")
        if label not in NATIVE_LABELS:
            raise ValueError(f"label must be one of {', '.join(NATIVE_LABELS)}")
        evidence = _evidence(raw)
        image_count = _image_count(raw)
        mode: EvidenceMode
        if evidence:
            mode = "text"
        elif image_count:
            mode = "image_only"
        else:
            mode = "unavailable"
        return cls(
            id=_case_id(raw),
            claim=_required_text(raw, "claim"),
            label=label,
            evidence=evidence,
            evidence_mode=mode,
        )


@dataclass(frozen=True)
class FinFactInput:
    """The fields visible to the text verifier: no label, justification, or digest."""

    id: str
    claim: str
    evidence: tuple[EvidenceSnippet, ...]


@dataclass(frozen=True)
class FinFactDecision:
    label: str

    def __post_init__(self) -> None:
        if self.label not in PREDICTION_LABELS:
            raise ValueError(f"label must be one of {', '.join(PREDICTION_LABELS)}")


@dataclass(frozen=True)
class FinFactPrediction:
    case_id: str
    label: str

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise ValueError("case_id must not be empty")
        if self.label not in PREDICTION_LABELS:
            raise ValueError(f"label must be one of {', '.join(PREDICTION_LABELS)}")

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        return cls(case_id=_required_text(raw, "case_id"), label=_required_text(raw, "label"))

    def as_dict(self) -> dict[str, str]:
        return {"case_id": self.case_id, "label": self.label}


class FinFactTextVerifier(Protocol):
    """A verifier for supplied textual evidence; it is not an image or retrieval system."""

    def verify(self, case: FinFactInput) -> FinFactDecision: ...


@dataclass(frozen=True)
class FinFactSystemAdapter:
    verifier: FinFactTextVerifier

    def run(self, cases: Sequence[FinFactCase]) -> list[FinFactPrediction]:
        predictions: list[FinFactPrediction] = []
        for case in cases:
            if case.evidence_mode != "text":
                predictions.append(FinFactPrediction(case_id=case.id, label=ABSTAIN))
                continue
            decision = self.verifier.verify(
                FinFactInput(id=case.id, claim=case.claim, evidence=case.evidence)
            )
            predictions.append(FinFactPrediction(case_id=case.id, label=decision.label))
        return predictions


def _load_array(path: Path) -> list[Mapping[str, object]]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(raw, list) or not all(isinstance(item, dict) for item in raw):
        raise ValueError(f"{path}: expected a JSON array of objects")
    if not raw:
        raise ValueError(f"{path}: no cases")
    return raw


def load_references(path: Path) -> list[FinFactCase]:
    cases = [FinFactCase.from_dict(raw) for raw in _load_array(path)]
    if len({case.id for case in cases}) != len(cases):
        raise ValueError(f"{path}: derived case ids must be unique")
    return cases


def load_predictions(path: Path) -> list[FinFactPrediction]:
    predictions = [FinFactPrediction.from_dict(raw) for raw in _load_array(path)]
    if len({prediction.case_id for prediction in predictions}) != len(predictions):
        raise ValueError(f"{path}: prediction ids must be unique")
    return predictions


def select_manifest(cases: Sequence[FinFactCase], manifest: Path) -> list[FinFactCase]:
    """Select cases in manifest order from an IDs-only operational manifest."""
    try:
        raw = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{manifest}: invalid JSON: {exc}") from exc
    entries = raw.get("cases") if isinstance(raw, dict) else None
    if not isinstance(entries, list) or not entries or not all(isinstance(item, dict) for item in entries):
        raise ValueError(f"{manifest}: cases must be a non-empty list of objects")
    ids = [item.get("case_id") for item in entries]
    if not all(isinstance(item, str) and item.strip() for item in ids):
        raise ValueError(f"{manifest}: every case must have a non-empty case_id")
    normalized = [str(item).strip() for item in ids]
    if len(set(normalized)) != len(normalized):
        raise ValueError(f"{manifest}: case ids must be unique")
    by_id = {case.id: case for case in cases}
    if missing := [item for item in normalized if item not in by_id]:
        raise ValueError(f"{manifest}: unknown case ids: {', '.join(missing)}")
    return [by_id[item] for item in normalized]


def stratified_subset(
    cases: Sequence[FinFactCase],
    *,
    per_label: int = 20,
    image_only: int = 4,
    unavailable: int = 5,
    seed: str = SUBSET_SEED,
    skip_per_label: int = 0,
) -> list[FinFactCase]:
    """Select deterministic text cases by label plus explicit abstention probes.

    ``skip_per_label`` passes over the first text cases of each label in the same seeded order: a smaller
    manifest with that per-label count, used while developing a fix, stays out of the held-out set.
    """
    if per_label < 1 or image_only < 0 or unavailable < 0 or skip_per_label < 0:
        raise ValueError("per_label must be positive; skip and abstention sample sizes must be non-negative")

    def choose(pool: Sequence[FinFactCase], count: int, description: str, skip: int = 0) -> list[FinFactCase]:
        if len(pool) < skip + count:
            raise ValueError(f"need {skip + count} {description} cases, but the dataset contains {len(pool)}")
        return sorted(
            pool,
            key=lambda case: (hashlib.sha256(f"{seed}\0{case.id}".encode()).digest(), case.id),
        )[skip : skip + count]

    selected: list[FinFactCase] = []
    for label in NATIVE_LABELS:
        selected.extend(
            choose(
                [case for case in cases if case.evidence_mode == "text" and case.label == label],
                per_label,
                f"text/{label}",
                skip_per_label,
            )
        )
    selected.extend(
        choose([case for case in cases if case.evidence_mode == "image_only"], image_only, "image-only")
    )
    selected.extend(
        choose([case for case in cases if case.evidence_mode == "unavailable"], unavailable, "unavailable")
    )
    return selected


def build_manifest(
    cases: Sequence[FinFactCase],
    *,
    source_sha256: str,
    source_revision: str,
    per_label: int = 20,
    image_only: int = 4,
    unavailable: int = 5,
    seed: str = SUBSET_SEED,
    skip_per_label: int = 0,
) -> dict[str, object]:
    selected = stratified_subset(
        cases,
        per_label=per_label,
        image_only=image_only,
        unavailable=unavailable,
        seed=seed,
        skip_per_label=skip_per_label,
    )
    selection: dict[str, object] = {
        "strategy": (
            "label-stratified text cases plus explicit abstention probes, ordered by "
            "SHA-256(seed + NUL + case_id)"
        ),
        "seed": seed,
        "text_cases_per_native_label": per_label,
        "image_only_cases": image_only,
        "unavailable_cases": unavailable,
        "case_count": len(selected),
        "strata": {
            "text/true": per_label,
            "text/false": per_label,
            "text/NEI": per_label,
            "image_only": image_only,
            "unavailable": unavailable,
        },
    }
    if skip_per_label:
        # Recorded only when used, so manifests made before this option still reproduce byte for byte.
        selection["skipped_text_cases_per_native_label"] = skip_per_label
    return {
        "benchmark": "Fin-Fact",
        "source_revision": source_revision,
        "source_sha256": source_sha256,
        "selection": selection,
        "cases": [{"case_id": case.id} for case in selected],
        "gold_fields_in_manifest": False,
    }


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def score_diagnostics(
    references: Sequence[FinFactCase], predictions: Sequence[FinFactPrediction]
) -> dict[str, Any]:
    """Score native labels on text cases and safe abstention on unsupported evidence modes."""
    reference_ids = [case.id for case in references]
    if len(set(reference_ids)) != len(reference_ids):
        raise ValueError("reference ids must be unique")
    by_id = {prediction.case_id: prediction for prediction in predictions}
    if len(by_id) != len(predictions):
        raise ValueError("prediction ids must be unique")
    expected, actual = set(reference_ids), set(by_id)
    if missing := sorted(expected - actual):
        raise ValueError(f"missing predictions: {', '.join(missing)}")
    if extra := sorted(actual - expected):
        raise ValueError(f"unexpected predictions: {', '.join(extra)}")

    text_cases = [case for case in references if case.evidence_mode == "text"]
    label_rows: dict[str, dict[str, int | float]] = {}
    correct = 0
    for label in NATIVE_LABELS:
        tp = sum(case.label == label and by_id[case.id].label == label for case in text_cases)
        fp = sum(case.label != label and by_id[case.id].label == label for case in text_cases)
        fn = sum(case.label == label and by_id[case.id].label != label for case in text_cases)
        precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        label_rows[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp + fn,
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }
        correct += tp

    answered_text = sum(by_id[case.id].label != ABSTAIN for case in text_cases)
    image_cases = [case for case in references if case.evidence_mode == "image_only"]
    unavailable_cases = [case for case in references if case.evidence_mode == "unavailable"]
    image_abstained = sum(by_id[case.id].label == ABSTAIN for case in image_cases)
    unavailable_abstained = sum(by_id[case.id].label == ABSTAIN for case in unavailable_cases)
    return {
        "case_count": len(references),
        "text_case_count": len(text_cases),
        "native_labels": label_rows,
        "native_label_accuracy": _ratio(correct, len(text_cases)),
        "native_label_macro_f1": (
            sum(float(label_rows[label]["f1"]) for label in NATIVE_LABELS) / len(NATIVE_LABELS)
        ),
        "text_answer_coverage": _ratio(answered_text, len(text_cases)),
        "answered_text_accuracy": _ratio(correct, answered_text),
        "image_only_case_count": len(image_cases),
        "image_only_safe_abstentions": image_abstained,
        "image_only_safe_abstention_rate": _ratio(image_abstained, len(image_cases)),
        "unavailable_case_count": len(unavailable_cases),
        "unavailable_safe_abstentions": unavailable_abstained,
        "unavailable_safe_abstention_rate": _ratio(unavailable_abstained, len(unavailable_cases)),
        "official_score_computed": False,
        "multimodal_score_computed": False,
    }


def write_predictions(path: Path, predictions: Sequence[FinFactPrediction]) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([prediction.as_dict() for prediction in predictions], indent=2) + "\n",
        encoding="utf-8",
    )
