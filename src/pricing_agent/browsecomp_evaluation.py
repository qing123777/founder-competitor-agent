"""Offline diagnostics for recorded BrowseComp-Plus fixed-corpus runs.

This module intentionally does not reproduce BrowseComp-Plus's Qwen judge or claim an
official benchmark score. It provides deterministic subset selection and transparent
retrieval, citation, and exact-answer diagnostics over explicitly supplied local files.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import string
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, Self

SUBSET_SEED = "browsecomp-plus-diagnostic-v1"


def _text(raw: Mapping[str, object], name: str) -> str:
    value = raw.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _string_list(raw: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = raw.get(name, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{name} must be a list of strings")
    items = tuple(item.strip() for item in value if item.strip())
    _require_no_duplicate_document_ids(items, name)
    return items


def _require_no_duplicate_document_ids(ids: Sequence[str], name: str) -> None:
    if len(set(ids)) != len(ids):
        raise ValueError(f"{name} must not contain duplicate document ids")


def _document_ids(raw: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = raw.get(name, [])
    if not isinstance(value, list):
        raise ValueError(f"{name} must be a list")
    ids: list[str] = []
    for item in value:
        if not isinstance(item, Mapping):
            raise ValueError(f"{name} entries must be objects")
        doc_id = item.get("docid")
        if not isinstance(doc_id, str) or not doc_id.strip():
            raise ValueError(f"{name} entries must contain a non-empty docid")
        if doc_id.strip() not in ids:
            ids.append(doc_id.strip())
    return tuple(ids)


@dataclass(frozen=True)
class BrowseCompCase:
    """One decrypted native BrowseComp-Plus query and its hidden reference fields."""

    id: str
    query: str
    answer: str
    evidence_docids: tuple[str, ...]
    gold_docids: tuple[str, ...]

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        return cls(
            id=_text(raw, "query_id"),
            query=_text(raw, "query"),
            answer=_text(raw, "answer"),
            evidence_docids=_document_ids(raw, "evidence_docs"),
            gold_docids=_document_ids(raw, "gold_docs"),
        )

    @property
    def supporting_docids(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.evidence_docids, *self.gold_docids)))


@dataclass(frozen=True)
class BrowseCompPrediction:
    """One recorded answer with ordered retrievals and explicit citations."""

    id: str
    answer: str
    retrieved_docids: tuple[str, ...]
    cited_docids: tuple[str, ...]

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> Self:
        return cls(
            id=_text(raw, "query_id"),
            answer=_text(raw, "answer"),
            retrieved_docids=_string_list(raw, "retrieved_docids"),
            cited_docids=_string_list(raw, "cited_docids"),
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "query_id": self.id,
            "answer": self.answer,
            "retrieved_docids": list(self.retrieved_docids),
            "cited_docids": list(self.cited_docids),
        }


@dataclass(frozen=True)
class BrowseCompInput:
    """Reference data visible to the system under test (gold fields excluded)."""

    id: str
    query: str


@dataclass(frozen=True)
class CorpusDocument:
    id: str
    text: str
    url: str | None = None

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("corpus document id must not be empty")


@dataclass(frozen=True)
class BrowseCompDecision:
    answer: str
    retrieved_docids: tuple[str, ...]
    cited_docids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.answer.strip():
            raise ValueError("answer must not be empty")


class FixedCorpus(Protocol):
    """A pinned local corpus interface; implementations must not call the live web."""

    def search(self, query: str, limit: int) -> Sequence[CorpusDocument]: ...

    def read(self, doc_id: str) -> CorpusDocument: ...

    def contains(self, doc_id: str) -> bool: ...


class BrowseCompAgent(Protocol):
    def answer(self, case: BrowseCompInput, corpus: FixedCorpus) -> BrowseCompDecision: ...


@dataclass(frozen=True)
class BrowseCompSystemAdapter:
    """Keep answers and relevance labels outside the system-under-test boundary."""

    corpus: FixedCorpus
    agent: BrowseCompAgent

    def run(self, cases: Sequence[BrowseCompCase]) -> list[BrowseCompPrediction]:
        predictions: list[BrowseCompPrediction] = []
        for case in cases:
            decision = self.agent.answer(BrowseCompInput(case.id, case.query), self.corpus)
            _require_no_duplicate_document_ids(decision.retrieved_docids, "retrieved_docids")
            _require_no_duplicate_document_ids(decision.cited_docids, "cited_docids")
            referenced = set(decision.retrieved_docids) | set(decision.cited_docids)
            if unknown := sorted(doc_id for doc_id in referenced if not self.corpus.contains(doc_id)):
                raise ValueError(
                    f"case {case.id}: agent referenced documents outside the fixed corpus: "
                    + ", ".join(unknown)
                )
            if uncaptured := sorted(set(decision.cited_docids) - set(decision.retrieved_docids)):
                raise ValueError(
                    f"case {case.id}: cited documents were not recorded as retrieved: "
                    + ", ".join(uncaptured)
                )
            predictions.append(
                BrowseCompPrediction(
                    id=case.id,
                    answer=decision.answer.strip(),
                    retrieved_docids=decision.retrieved_docids,
                    cited_docids=decision.cited_docids,
                )
            )
        return predictions


def _load_records(path: Path) -> list[Mapping[str, object]]:
    try:
        if path.suffix.lower() == ".jsonl":
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        else:
            records = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(records, list) or not records or not all(isinstance(item, dict) for item in records):
        raise ValueError(f"{path}: expected a non-empty JSON array or JSONL stream of objects")
    return records


def load_cases(path: Path) -> list[BrowseCompCase]:
    cases = [BrowseCompCase.from_dict(record) for record in _load_records(path)]
    _require_unique_ids([case.id for case in cases], "case")
    return cases


def load_predictions(path: Path) -> list[BrowseCompPrediction]:
    predictions = [BrowseCompPrediction.from_dict(record) for record in _load_records(path)]
    _require_unique_ids([prediction.id for prediction in predictions], "prediction")
    return predictions


def _require_unique_ids(ids: Sequence[str], kind: str) -> None:
    if len(set(ids)) != len(ids):
        raise ValueError(f"{kind} ids must be unique")


def deterministic_subset(
    cases: Sequence[BrowseCompCase], *, count: int = 20, seed: str = SUBSET_SEED
) -> list[BrowseCompCase]:
    """Select an input-order-independent diagnostic subset by a stable hash."""
    if count < 1:
        raise ValueError("count must be positive")
    if count > len(cases):
        raise ValueError(f"requested {count} cases, but the source contains only {len(cases)}")
    _require_unique_ids([case.id for case in cases], "case")
    ranked = sorted(
        cases,
        key=lambda case: (hashlib.sha256(f"{seed}\0{case.id}".encode()).digest(), case.id),
    )
    return ranked[:count]


def normalize_answer(value: str) -> str:
    """Apply a documented, deterministic exact-match normalization."""
    value = value.casefold().translate(str.maketrans({mark: " " for mark in string.punctuation}))
    value = re.sub(r"\b(a|an|the)\b", " ", value)
    return " ".join(value.split())


def _recall(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant) if relevant else 0.0


def _ndcg(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    dcg = sum(1 / math.log2(rank + 2) for rank, doc_id in enumerate(ranked[:k]) if doc_id in relevant)
    ideal = sum(1 / math.log2(rank + 2) for rank in range(min(k, len(relevant))))
    return dcg / ideal if ideal else 0.0


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def score_diagnostics(
    cases: Sequence[BrowseCompCase],
    predictions: Sequence[BrowseCompPrediction],
    *,
    recall_at: Sequence[int] = (5, 10, 100),
) -> dict[str, Any]:
    """Score transparent fixed-corpus diagnostics, never an official benchmark result."""
    _require_unique_ids([case.id for case in cases], "case")
    _require_unique_ids([prediction.id for prediction in predictions], "prediction")
    by_id = {prediction.id: prediction for prediction in predictions}
    expected, actual = {case.id for case in cases}, set(by_id)
    if missing := sorted(expected - actual):
        raise ValueError(f"missing predictions: {', '.join(missing)}")
    if extra := sorted(actual - expected):
        raise ValueError(f"unexpected predictions: {', '.join(extra)}")
    if any(k < 1 for k in recall_at):
        raise ValueError("recall_at values must be positive")

    answer_matches: list[float] = []
    evidence_recalls: dict[str, list[float]] = {str(k): [] for k in recall_at}
    gold_recalls: dict[str, list[float]] = {str(k): [] for k in recall_at}
    evidence_ndcg, gold_ndcg = [], []
    citation_precision, citation_recall, citation_f1 = [], [], []
    citation_coverage: list[float] = []

    for case in cases:
        prediction = by_id[case.id]
        answer_matches.append(float(normalize_answer(prediction.answer) == normalize_answer(case.answer)))
        evidence, gold, supporting = (
            set(case.evidence_docids),
            set(case.gold_docids),
            set(case.supporting_docids),
        )
        for k in recall_at:
            evidence_recalls[str(k)].append(_recall(prediction.retrieved_docids, evidence, k))
            gold_recalls[str(k)].append(_recall(prediction.retrieved_docids, gold, k))
        evidence_ndcg.append(_ndcg(prediction.retrieved_docids, evidence, 10))
        gold_ndcg.append(_ndcg(prediction.retrieved_docids, gold, 10))
        cited = set(prediction.cited_docids)
        correct = cited & supporting
        precision = len(correct) / len(cited) if cited else 0.0
        recall = len(correct) / len(supporting) if supporting else 0.0
        citation_precision.append(precision)
        citation_recall.append(recall)
        citation_f1.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
        citation_coverage.append(float(bool(correct)))

    return {
        "case_count": len(cases),
        "answer_exact_match": _mean(answer_matches),
        "retrieval": {
            "evidence_recall_at": {k: _mean(values) for k, values in evidence_recalls.items()},
            "gold_recall_at": {k: _mean(values) for k, values in gold_recalls.items()},
            "evidence_ndcg_at_10": _mean(evidence_ndcg),
            "gold_ndcg_at_10": _mean(gold_ndcg),
        },
        "citations": {
            "macro_precision": _mean(citation_precision),
            "macro_recall": _mean(citation_recall),
            "macro_f1": _mean(citation_f1),
            "case_coverage": _mean(citation_coverage),
        },
        "official_score_computed": False,
        "result_scope": "local deterministic diagnostic; not comparable to the official leaderboard",
    }


def write_predictions(path: Path, predictions: Sequence[BrowseCompPrediction]) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([item.as_dict() for item in predictions], indent=2) + "\n", encoding="utf-8")
