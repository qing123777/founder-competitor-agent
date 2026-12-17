"""Deterministic loading and diagnostic scoring for the AVeriTeC benchmark.

AVeriTeC's official scorer combines verdict correctness with semantic evidence matching.  This module does
not reimplement that metric: it validates the native files and reports transparent local diagnostics while
keeping the prediction file compatible with the upstream scorer.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, Self

VERDICTS = (
    "Supported",
    "Refuted",
    "Not Enough Evidence",
    "Conflicting Evidence/Cherrypicking",
)

SUBSET_SEED = "averitec-dev-balanced-v1"


def _required_text(raw: Mapping[str, object], name: str) -> str:
    value = raw.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _case_id(raw: Mapping[str, object], position: int) -> str:
    value = raw.get("claim_id", raw.get("id", position))
    if isinstance(value, (str, int)) and str(value).strip():
        return str(value).strip()
    raise ValueError("claim_id must be a string or integer")


def _questions(raw: Mapping[str, object]) -> tuple[Mapping[str, object], ...]:
    value = raw.get("questions", ())
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError("questions must be a list of objects")
    questions = tuple(value)
    _validate_questions(questions)
    return questions


def _validate_questions(questions: Sequence[Mapping[str, object]]) -> None:
    """Require the QA fields that the upstream scorer indexes directly."""
    for question in questions:
        text = question.get("question")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("each question must contain non-empty question text")
        answers = question.get("answers", ())
        if isinstance(answers, Mapping):
            answers = [answers]
        if not isinstance(answers, list):
            raise ValueError("question answers must be an object or list of objects")
        for answer in answers:
            if not isinstance(answer, Mapping):
                raise ValueError("question answers must be objects")
            answer_text = answer.get("answer")
            if not isinstance(answer_text, str) or not answer_text.strip():
                raise ValueError("each answer must contain non-empty answer text")


def _source_urls(questions: Sequence[Mapping[str, object]]) -> tuple[str, ...]:
    _validate_questions(questions)
    urls: list[str] = []
    for question in questions:
        answers = question.get("answers", ())
        if isinstance(answers, dict):
            answers = [answers]
        if not isinstance(answers, list):
            raise ValueError("question answers must be an object or list of objects")
        for answer in answers:
            if not isinstance(answer, dict):
                raise ValueError("question answers must be objects")
            url = answer.get("source_url")
            if isinstance(url, str) and url.strip() and url.strip() not in urls:
                urls.append(url.strip())
    return tuple(urls)


@dataclass(frozen=True)
class AVeriTeCCase:
    """One native AVeriTeC reference case."""

    id: str
    claim: str
    label: str
    questions: tuple[Mapping[str, object], ...]
    source_urls: tuple[str, ...]

    @classmethod
    def from_dict(cls, raw: Mapping[str, object], position: int) -> Self:
        label = _required_text(raw, "label")
        if label not in VERDICTS:
            raise ValueError(f"label must be one of {', '.join(VERDICTS)}")
        questions = _questions(raw)
        return cls(
            id=_case_id(raw, position),
            claim=_required_text(raw, "claim"),
            label=label,
            questions=questions,
            source_urls=_source_urls(questions),
        )


@dataclass(frozen=True)
class AVeriTeCPrediction:
    """One prediction in the native upstream shape, plus optional retrieval URLs for diagnostics."""

    id: str
    label: str
    questions: tuple[Mapping[str, object], ...]
    justification: str | None = None
    retrieved_source_urls: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.label not in VERDICTS:
            raise ValueError(f"label must be one of {', '.join(VERDICTS)}")
        _validate_questions(self.questions)

    @classmethod
    def from_dict(cls, raw: Mapping[str, object], position: int) -> Self:
        label = _required_text(raw, "label")
        if label not in VERDICTS:
            raise ValueError(f"label must be one of {', '.join(VERDICTS)}")
        questions = _questions(raw)
        explicit = raw.get("retrieved_source_urls", [])
        if not isinstance(explicit, list) or not all(isinstance(item, str) for item in explicit):
            raise ValueError("retrieved_source_urls must be a list of strings")
        urls = [item.strip() for item in explicit if item.strip()]
        for url in _source_urls(questions):
            if url not in urls:
                urls.append(url)
        justification = raw.get("justification")
        if justification is not None and not isinstance(justification, str):
            raise ValueError("justification must be a string")
        return cls(
            id=_case_id(raw, position),
            label=label,
            questions=questions,
            justification=justification,
            retrieved_source_urls=tuple(urls),
        )

    def official_dict(self) -> dict[str, object]:
        """Return only fields accepted by the official AVeriTeC scorer."""
        out: dict[str, object] = {"label": self.label, "questions": list(self.questions)}
        if self.justification is not None:
            out["justification"] = self.justification
        return out


@dataclass(frozen=True)
class AVeriTeCInput:
    """The only reference fields visible to a system under test."""

    id: str
    claim: str


@dataclass(frozen=True)
class EvidenceDocument:
    """One document from the downloaded, frozen AVeriTeC knowledge store."""

    url: str
    text: str

    def __post_init__(self) -> None:
        if not self.url.strip():
            raise ValueError("evidence document url must not be empty")


@dataclass(frozen=True)
class VerifierDecision:
    """Native AVeriTeC output produced without access to the gold verdict or evidence."""

    label: str
    questions: tuple[Mapping[str, object], ...]
    justification: str | None = None

    def __post_init__(self) -> None:
        if self.label not in VERDICTS:
            raise ValueError(f"label must be one of {', '.join(VERDICTS)}")


class FrozenKnowledgeStore(Protocol):
    """Boundary around a pinned local copy of AVeriTeC's provided knowledge store."""

    def documents(self, case_id: str) -> Sequence[EvidenceDocument]: ...


class AVeriTeCVerifier(Protocol):
    """A system that retrieves/reasons only over the documents it receives."""

    def verify(self, case: AVeriTeCInput, documents: Sequence[EvidenceDocument]) -> VerifierDecision: ...


@dataclass(frozen=True)
class AVeriTeCSystemAdapter:
    """Run native cases through an injected verifier over a frozen knowledge store.

    The adapter intentionally gives the verifier only an ID and claim. Gold labels, questions, answers and
    source URLs remain outside the system-under-test boundary.
    """

    knowledge_store: FrozenKnowledgeStore
    verifier: AVeriTeCVerifier

    def run(self, cases: Sequence[AVeriTeCCase]) -> list[AVeriTeCPrediction]:
        predictions: list[AVeriTeCPrediction] = []
        for case in cases:
            documents = tuple(self.knowledge_store.documents(case.id))
            decision = self.verifier.verify(AVeriTeCInput(id=case.id, claim=case.claim), documents)
            cited = _source_urls(decision.questions)
            provided_urls = {document.url for document in documents}
            if unknown := sorted(set(cited) - provided_urls):
                raise ValueError(
                    f"case {case.id}: verifier cited documents outside the frozen knowledge store: "
                    + ", ".join(unknown)
                )
            predictions.append(
                AVeriTeCPrediction(
                    id=case.id,
                    label=decision.label,
                    questions=decision.questions,
                    justification=decision.justification,
                    retrieved_source_urls=cited,
                )
            )
        return predictions


def run_system_adapter(
    references: Sequence[AVeriTeCCase], adapter: AVeriTeCSystemAdapter, output: Path
) -> list[AVeriTeCPrediction]:
    """Run every reference once and write a native prediction file for the official scorer."""
    predictions = adapter.run(references)
    write_official_predictions(output, predictions)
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


def load_references(path: Path) -> list[AVeriTeCCase]:
    """Load an official AVeriTeC train/development JSON file."""
    return [AVeriTeCCase.from_dict(raw, position) for position, raw in enumerate(_load_array(path))]


def load_predictions(path: Path) -> list[AVeriTeCPrediction]:
    """Load predictions in the official JSON-array format."""
    return [AVeriTeCPrediction.from_dict(raw, position) for position, raw in enumerate(_load_array(path))]


def align_native_predictions(
    references: Sequence[AVeriTeCCase], predictions: Sequence[AVeriTeCPrediction]
) -> list[AVeriTeCPrediction]:
    """Bind native predictions to reference IDs by their official positional contract.

    The upstream prediction format deliberately contains no claim ID: row ``n`` answers reference row ``n``.
    Internal IDs assigned while loading such a file are therefore only positions and must never be compared
    with arbitrary manifest claim IDs.
    """
    if len(predictions) != len(references):
        raise ValueError(
            f"native prediction count {len(predictions)} does not match reference count {len(references)}"
        )
    return [
        AVeriTeCPrediction(
            id=reference.id,
            label=prediction.label,
            questions=prediction.questions,
            justification=prediction.justification,
            retrieved_source_urls=prediction.retrieved_source_urls,
        )
        for reference, prediction in zip(references, predictions, strict=True)
    ]


def select_manifest(cases: Sequence[AVeriTeCCase], manifest: Path) -> list[AVeriTeCCase]:
    """Select cases in manifest order from an IDs-only operational manifest."""
    try:
        raw = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{manifest}: invalid JSON: {exc}") from exc
    entries = raw.get("cases") if isinstance(raw, dict) else None
    if not isinstance(entries, list) or not entries or not all(isinstance(item, dict) for item in entries):
        raise ValueError(f"{manifest}: cases must be a non-empty list of objects")
    ids = [item.get("claim_id") for item in entries]
    if not all(isinstance(item, str) and item.strip() for item in ids):
        raise ValueError(f"{manifest}: every case must have a non-empty claim_id")
    normalized = [str(item).strip() for item in ids]
    if len(set(normalized)) != len(normalized):
        raise ValueError(f"{manifest}: case ids must be unique")
    by_id = {case.id: case for case in cases}
    if missing := [item for item in normalized if item not in by_id]:
        raise ValueError(f"{manifest}: unknown case ids: {', '.join(missing)}")
    return [by_id[item] for item in normalized]


def stratified_subset(
    cases: Sequence[AVeriTeCCase], *, per_verdict: int = 25, seed: str = SUBSET_SEED
) -> list[AVeriTeCCase]:
    """Choose a deterministic, balanced subset without depending on input order."""
    if per_verdict < 1:
        raise ValueError("per_verdict must be positive")
    chosen: list[AVeriTeCCase] = []
    for verdict in VERDICTS:
        candidates = [case for case in cases if case.label == verdict]
        if len(candidates) < per_verdict:
            raise ValueError(
                f"need {per_verdict} {verdict!r} cases, but the split contains only {len(candidates)}"
            )
        candidates.sort(
            key=lambda case: (
                hashlib.sha256(f"{seed}\0{case.id}".encode()).digest(),
                case.id,
            )
        )
        chosen.extend(candidates[:per_verdict])
    return chosen


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def score_diagnostics(
    references: Sequence[AVeriTeCCase],
    predictions: Sequence[AVeriTeCPrediction],
    *,
    recall_at: Sequence[int] = (1, 5, 10),
) -> dict[str, Any]:
    """Report native verdict and exact-URL retrieval diagnostics.

    This is deliberately not called the AVeriTeC score.  Run the emitted native prediction file through the
    official upstream evaluator for semantic QA/evidence matching and the benchmark score of record.
    """
    by_id = {prediction.id: prediction for prediction in predictions}
    if len(by_id) != len(predictions):
        raise ValueError("prediction ids must be unique")
    expected = {case.id for case in references}
    actual = set(by_id)
    if missing := sorted(expected - actual):
        raise ValueError(f"missing predictions: {', '.join(missing)}")
    if extra := sorted(actual - expected):
        raise ValueError(f"unexpected predictions: {', '.join(extra)}")

    labels: dict[str, dict[str, int | float]] = {}
    correct = 0
    for verdict in VERDICTS:
        tp = sum(case.label == verdict and by_id[case.id].label == verdict for case in references)
        fp = sum(case.label != verdict and by_id[case.id].label == verdict for case in references)
        fn = sum(case.label == verdict and by_id[case.id].label != verdict for case in references)
        precision, recall = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        labels[verdict] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp + fn,
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }
        correct += tp

    evidence_cases = [case for case in references if case.source_urls]
    retrieval: dict[str, float] = {}
    for k in recall_at:
        if k < 1:
            raise ValueError("recall_at values must be positive")
        values = []
        for case in evidence_cases:
            found = set(by_id[case.id].retrieved_source_urls[:k]).intersection(case.source_urls)
            values.append(len(found) / len(case.source_urls))
        retrieval[str(k)] = sum(values) / len(values) if values else 0.0

    return {
        "case_count": len(references),
        "verdicts": labels,
        "verdict_accuracy": _ratio(correct, len(references)),
        "verdict_macro_f1": sum(float(labels[label]["f1"]) for label in VERDICTS) / len(VERDICTS),
        "exact_url_recall_at": retrieval,
        "evidence_cases": len(evidence_cases),
        "official_score_computed": False,
    }


def write_official_predictions(path: Path, predictions: Sequence[AVeriTeCPrediction]) -> None:
    """Write predictions consumable by the official upstream ``eval.py`` without local-only fields."""
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([item.official_dict() for item in predictions], indent=2) + "\n", encoding="utf-8"
    )
