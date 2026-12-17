"""Offline preparation and leakage-safe evaluation helpers for FinDER.

FinDER's paper uses RAGAS LLM-judge metrics. This module can aggregate recorded
native judgments, but deliberately never invokes a model, downloads data, or
pretends that deterministic string diagnostics are the native benchmark score.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, Self

SUBSET_SEED = "finder-paper-10pct-v1"
DEFAULT_SUBSET_SIZE = 570


def _required_text(raw: Mapping[str, object], name: str) -> str:
    value = raw.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _string(raw: Mapping[str, object], name: str) -> str:
    value = raw.get(name)
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    return value.strip()


@dataclass(frozen=True)
class FinDERCase:
    """One native FinDER query/evidence/answer triplet."""

    id: str
    query: str
    references: tuple[str, ...]
    answer: str
    reasoning: bool
    category: str
    task_type: str

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        references = raw.get("references")
        if (
            not isinstance(references, list)
            or not references
            or not all(isinstance(item, str) and item.strip() for item in references)
        ):
            raise ValueError("references must be a non-empty list of non-empty strings")
        reasoning = raw.get("reasoning")
        if not isinstance(reasoning, bool):
            raise ValueError("reasoning must be a boolean")
        return cls(
            id=_required_text(raw, "_id"),
            query=_required_text(raw, "text"),
            references=tuple(item.strip() for item in references),
            answer=_string(raw, "answer"),
            reasoning=reasoning,
            category=_required_text(raw, "category"),
            task_type=_required_text(raw, "type"),
        )


@dataclass(frozen=True)
class FinDERInput:
    """The only benchmark fields visible to the system under test."""

    id: str
    query: str


@dataclass(frozen=True)
class FinDERDocument:
    """One paragraph from an independently frozen 10-K retrieval corpus."""

    id: str
    text: str

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.text.strip():
            raise ValueError("document id and text must be non-empty")


@dataclass(frozen=True)
class FinDERDecision:
    """A system answer and its ranked retrieval IDs."""

    answer: str
    retrieved_document_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(set(self.retrieved_document_ids)) != len(self.retrieved_document_ids):
            raise ValueError("retrieved document ids must be unique")


@dataclass(frozen=True)
class FinDERPrediction:
    """Recorded output used by the offline evaluator."""

    id: str
    answer: str
    retrieved_contexts: tuple[str, ...]

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        contexts = raw.get("retrieved_contexts")
        if not isinstance(contexts, list) or not all(isinstance(item, str) for item in contexts):
            raise ValueError("retrieved_contexts must be a list of strings")
        return cls(
            id=_required_text(raw, "_id"),
            answer=_string(raw, "answer"),
            retrieved_contexts=tuple(item.strip() for item in contexts if item.strip()),
        )

    def as_dict(self) -> dict[str, object]:
        return {"_id": self.id, "answer": self.answer, "retrieved_contexts": list(self.retrieved_contexts)}


@dataclass(frozen=True)
class FinDERJudgeScore:
    """Recorded RAGAS scores corresponding to the metrics used in the paper."""

    id: str
    context_recall: float
    context_precision: float
    answer_correctness: float
    faithfulness: float

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        values: dict[str, float] = {}
        for name in ("context_recall", "context_precision", "answer_correctness", "faithfulness"):
            value = raw.get(name)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"{name} must be a number from 0 to 1")
            values[name] = float(value)
            if not 0.0 <= values[name] <= 1.0:
                raise ValueError(f"{name} must be a number from 0 to 1")
        return cls(id=_required_text(raw, "_id"), **values)


JUDGE_METADATA_FIELDS = (
    "ragas_version",
    "judge_provider",
    "judge_model",
    "judge_model_revision",
    "prompt_revision",
    "temperature",
    "retrieval_depth",
    "created_at",
)


@dataclass(frozen=True)
class FinDERJudgeBundle:
    metadata: Mapping[str, object]
    scores: tuple[FinDERJudgeScore, ...]


class FrozenFinDERCorpus(Protocol):
    """A caller-provided, pinned corpus; it must not be built from gold references."""

    def documents(self, case_id: str) -> Sequence[FinDERDocument]: ...


class FinDERSystem(Protocol):
    def answer(self, case: FinDERInput, documents: Sequence[FinDERDocument]) -> FinDERDecision: ...


@dataclass(frozen=True)
class FinDERSystemAdapter:
    """Run queries without exposing answers, references, categories, or task labels."""

    corpus: FrozenFinDERCorpus
    system: FinDERSystem

    def run(self, cases: Sequence[FinDERCase]) -> list[FinDERPrediction]:
        predictions: list[FinDERPrediction] = []
        for case in cases:
            documents = tuple(self.corpus.documents(case.id))
            by_id = {document.id: document for document in documents}
            if len(by_id) != len(documents):
                raise ValueError(f"case {case.id}: corpus document ids must be unique")
            decision = self.system.answer(FinDERInput(case.id, case.query), documents)
            if unknown := [item for item in decision.retrieved_document_ids if item not in by_id]:
                raise ValueError(
                    f"case {case.id}: system returned ids outside the frozen corpus: {', '.join(unknown)}"
                )
            predictions.append(
                FinDERPrediction(
                    id=case.id,
                    answer=decision.answer,
                    retrieved_contexts=tuple(by_id[item].text for item in decision.retrieved_document_ids),
                )
            )
        return predictions


def _load_records(path: Path) -> list[Mapping[str, object]]:
    try:
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".jsonl":
            raw: object = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(raw, list) or not raw or not all(isinstance(item, dict) for item in raw):
        raise ValueError(f"{path}: expected a non-empty JSON array or JSONL sequence of objects")
    return raw


def load_cases(path: Path) -> list[FinDERCase]:
    cases = [FinDERCase.from_dict(raw) for raw in _load_records(path)]
    if len({case.id for case in cases}) != len(cases):
        raise ValueError("FinDER case ids must be unique")
    return cases


def load_predictions(path: Path) -> list[FinDERPrediction]:
    return [FinDERPrediction.from_dict(raw) for raw in _load_records(path)]


def load_judge_scores(path: Path) -> FinDERJudgeBundle:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(raw, dict) or not isinstance(raw.get("metadata"), dict):
        raise ValueError(f"{path}: judge scores must contain metadata and scores")
    metadata = raw["metadata"]
    missing = [name for name in JUDGE_METADATA_FIELDS if name not in metadata]
    if missing:
        raise ValueError(f"{path}: missing judge metadata: {', '.join(missing)}")
    scores = raw.get("scores")
    if not isinstance(scores, list) or not scores or not all(isinstance(item, dict) for item in scores):
        raise ValueError(f"{path}: scores must be a non-empty array of objects")
    return FinDERJudgeBundle(
        metadata=dict(metadata), scores=tuple(FinDERJudgeScore.from_dict(x) for x in scores)
    )


def select_manifest(cases: Sequence[FinDERCase], manifest: Path) -> list[FinDERCase]:
    """Select cases in manifest order without exposing their gold fields to the system adapter."""
    try:
        raw = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{manifest}: invalid JSON: {exc}") from exc
    entries = raw.get("cases") if isinstance(raw, dict) else None
    if not isinstance(entries, list) or not entries or not all(isinstance(item, dict) for item in entries):
        raise ValueError(f"{manifest}: cases must be a non-empty list of objects")
    ids = [item.get("_id") for item in entries]
    if not all(isinstance(item, str) and item.strip() for item in ids):
        raise ValueError(f"{manifest}: every manifest case must have a non-empty _id")
    normalized_ids = [str(item).strip() for item in ids]
    if len(set(normalized_ids)) != len(normalized_ids):
        raise ValueError(f"{manifest}: case ids must be unique")
    by_id = {case.id: case for case in cases}
    if missing := [item for item in normalized_ids if item not in by_id]:
        raise ValueError(f"{manifest}: unknown case ids: {', '.join(missing)}")
    return [by_id[item] for item in normalized_ids]


def stratified_subset(
    cases: Sequence[FinDERCase], *, sample_size: int = DEFAULT_SUBSET_SIZE, seed: str = SUBSET_SEED
) -> list[FinDERCase]:
    """Select a stable proportional sample across category and reasoning strata."""
    if not 1 <= sample_size <= len(cases):
        raise ValueError("sample_size must be between 1 and the number of cases")
    strata: dict[tuple[str, bool], list[FinDERCase]] = defaultdict(list)
    for case in cases:
        strata[(case.category, case.reasoning)].append(case)

    exact = {key: sample_size * len(items) / len(cases) for key, items in strata.items()}
    quotas = {key: int(value) for key, value in exact.items()}
    remaining = sample_size - sum(quotas.values())
    remainder_order = sorted(
        strata,
        key=lambda key: (-(exact[key] - quotas[key]), key[0].casefold(), key[1]),
    )
    for key in remainder_order[:remaining]:
        quotas[key] += 1

    chosen: list[FinDERCase] = []
    for key in sorted(strata, key=lambda item: (item[0].casefold(), item[1])):
        ranked = sorted(
            strata[key],
            key=lambda case: (hashlib.sha256(f"{seed}\0{case.id}".encode()).digest(), case.id),
        )
        chosen.extend(ranked[: quotas[key]])
    return chosen


_NON_WORD = re.compile(r"[^\w]+", re.UNICODE)


def _normalize(text: str) -> str:
    return " ".join(_NON_WORD.sub(" ", text.casefold()).split())


def _token_f1(reference: str, prediction: str) -> float:
    reference_tokens = _normalize(reference).split()
    prediction_tokens = _normalize(prediction).split()
    if not reference_tokens or not prediction_tokens:
        return float(reference_tokens == prediction_tokens)
    reference_counts = {token: reference_tokens.count(token) for token in set(reference_tokens)}
    prediction_counts = {token: prediction_tokens.count(token) for token in set(prediction_tokens)}
    common = sum(min(count, prediction_counts.get(token, 0)) for token, count in reference_counts.items())
    precision, recall = common / len(prediction_tokens), common / len(reference_tokens)
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def _validate_ids[ScoredItem: (FinDERPrediction, FinDERJudgeScore)](
    reference_ids: set[str], items: Sequence[ScoredItem], name: str
) -> dict[str, ScoredItem]:
    by_id = {item.id: item for item in items}
    if len(by_id) != len(items):
        raise ValueError(f"{name} ids must be unique")
    if missing := sorted(reference_ids - set(by_id)):
        raise ValueError(f"missing {name}: {', '.join(missing)}")
    if extra := sorted(set(by_id) - reference_ids):
        raise ValueError(f"unexpected {name}: {', '.join(extra)}")
    return by_id


def score_offline(
    references: Sequence[FinDERCase],
    predictions: Sequence[FinDERPrediction],
    *,
    judge_scores: Sequence[FinDERJudgeScore] | None = None,
    recall_at: Sequence[int] = (1, 5, 10),
) -> dict[str, Any]:
    """Score deterministic diagnostics and, when provided, aggregate native RAGAS judgments."""
    reference_ids = {case.id for case in references}
    if len(reference_ids) != len(references):
        raise ValueError("reference ids must be unique")
    predictions_by_id = _validate_ids(reference_ids, predictions, "predictions")

    exact_matches: list[float] = []
    token_f1: list[float] = []
    recalls: dict[int, list[float]] = {k: [] for k in recall_at}
    for k in recall_at:
        if k < 1:
            raise ValueError("recall_at values must be positive")
    for case in references:
        prediction = predictions_by_id[case.id]
        assert isinstance(prediction, FinDERPrediction)
        exact_matches.append(float(_normalize(prediction.answer) == _normalize(case.answer)))
        token_f1.append(_token_f1(case.answer, prediction.answer))
        gold = {_normalize(item) for item in case.references}
        for k in recall_at:
            found = {_normalize(item) for item in prediction.retrieved_contexts[:k]} & gold
            recalls[k].append(len(found) / len(gold))

    native: dict[str, object] = {"computed": False, "framework": "RAGAS LLM judge"}
    if judge_scores is not None:
        scores_by_id = _validate_ids(reference_ids, judge_scores, "judge scores")
        fields = ("context_recall", "context_precision", "answer_correctness", "faithfulness")
        native = {
            "computed": True,
            "framework": "RAGAS LLM judge",
            **{
                field: sum(float(getattr(scores_by_id[case.id], field)) for case in references)
                / len(references)
                for field in fields
            },
        }
    return {
        "case_count": len(references),
        "native_metrics": native,
        "diagnostics": {
            "normalized_answer_exact_match": sum(exact_matches) / len(exact_matches),
            "answer_token_f1": sum(token_f1) / len(token_f1),
            "exact_context_recall_at": {str(k): sum(values) / len(values) for k, values in recalls.items()},
        },
    }


def write_predictions(path: Path, predictions: Sequence[FinDERPrediction]) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([item.as_dict() for item in predictions], indent=2) + "\n", encoding="utf-8")
