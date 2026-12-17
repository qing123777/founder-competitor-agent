from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from pricing_agent.browsecomp_evaluation import (
    BrowseCompCase,
    BrowseCompDecision,
    BrowseCompInput,
    BrowseCompSystemAdapter,
    CorpusDocument,
    FixedCorpus,
    deterministic_subset,
    load_cases,
    load_predictions,
    normalize_answer,
    score_diagnostics,
)


def fixtures() -> tuple[Path, Path]:
    root = Path(__file__).parents[1] / "evaluation" / "fixtures"
    return root / "browsecomp_plus_cases_sample.json", root / "browsecomp_plus_predictions_sample.json"


def test_scores_fixed_corpus_retrieval_citations_and_answers() -> None:
    cases_path, predictions_path = fixtures()

    report = score_diagnostics(load_cases(cases_path), load_predictions(predictions_path), recall_at=(1, 3))

    assert report["case_count"] == 3
    assert report["answer_exact_match"] == pytest.approx(2 / 3)
    assert report["retrieval"]["evidence_recall_at"] == {
        "1": pytest.approx(1 / 6),
        "3": pytest.approx(5 / 6),
    }
    assert report["retrieval"]["gold_recall_at"] == {
        "1": pytest.approx(1 / 3),
        "3": 1.0,
    }
    assert report["citations"] == {
        "macro_precision": pytest.approx(0.5),
        "macro_recall": pytest.approx((2 / 3 + 1 / 2) / 3),
        "macro_f1": pytest.approx((0.8 + 0.5) / 3),
        "case_coverage": pytest.approx(2 / 3),
    }
    assert report["official_score_computed"] is False
    assert "not comparable" in report["result_scope"]


def test_answer_normalization_is_documented_and_deterministic() -> None:
    assert normalize_answer(" The Silver-Finch! ") == normalize_answer("silver finch")


def test_refuses_missing_extra_and_duplicate_predictions() -> None:
    cases_path, predictions_path = fixtures()
    cases, predictions = load_cases(cases_path), load_predictions(predictions_path)

    with pytest.raises(ValueError, match="missing predictions: synthetic-003"):
        score_diagnostics(cases, predictions[:-1])
    with pytest.raises(ValueError, match="prediction ids must be unique"):
        score_diagnostics(cases, [*predictions, predictions[0]])


def test_prediction_loader_rejects_duplicate_retrievals_instead_of_changing_their_ranks(
    tmp_path: Path,
) -> None:
    predictions = tmp_path / "predictions.json"
    predictions.write_text(
        json.dumps(
            [
                {
                    "query_id": "rank-sensitive",
                    "answer": "Answer",
                    "retrieved_docids": ["irrelevant", "irrelevant", "relevant"],
                    "cited_docids": [],
                }
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="retrieved_docids must not contain duplicate document ids"):
        load_predictions(predictions)


def test_deterministic_subset_is_input_order_independent_and_contains_no_gold() -> None:
    cases_path, _ = fixtures()
    cases = load_cases(cases_path)

    selected = deterministic_subset(cases, count=2, seed="fixed")
    reversed_selected = deterministic_subset(list(reversed(cases)), count=2, seed="fixed")

    assert [case.id for case in selected] == [case.id for case in reversed_selected]
    manifest_rows = [{"query_id": case.id} for case in selected]
    assert "answer" not in json.dumps(manifest_rows)
    assert "docid" not in json.dumps(manifest_rows)


class MemoryCorpus:
    def __init__(self, documents: Sequence[CorpusDocument]) -> None:
        self.documents = {document.id: document for document in documents}

    def search(self, query: str, limit: int) -> Sequence[CorpusDocument]:
        return list(self.documents.values())[:limit]

    def read(self, doc_id: str) -> CorpusDocument:
        return self.documents[doc_id]

    def contains(self, doc_id: str) -> bool:
        return doc_id in self.documents


class RecordingAgent:
    def __init__(self, decision: BrowseCompDecision) -> None:
        self.decision = decision
        self.seen: list[BrowseCompInput] = []

    def answer(self, case: BrowseCompInput, corpus: FixedCorpus) -> BrowseCompDecision:
        self.seen.append(case)
        return self.decision


def one_case() -> BrowseCompCase:
    return BrowseCompCase(
        id="secret-case",
        query="Visible question",
        answer="Hidden answer",
        evidence_docids=("hidden-evidence",),
        gold_docids=("hidden-gold",),
    )


def test_system_adapter_hides_gold_and_accepts_only_fixed_corpus_ids() -> None:
    corpus = MemoryCorpus([CorpusDocument("seen-doc", "Fixed text")])
    agent = RecordingAgent(BrowseCompDecision("An answer", ("seen-doc",), ("seen-doc",)))

    prediction = BrowseCompSystemAdapter(corpus, agent).run([one_case()])[0]

    assert agent.seen == [BrowseCompInput("secret-case", "Visible question")]
    assert prediction.retrieved_docids == ("seen-doc",)
    assert not hasattr(agent.seen[0], "answer")
    assert not hasattr(agent.seen[0], "gold_docids")


def test_system_adapter_rejects_unknown_or_unretrieved_citations() -> None:
    corpus = MemoryCorpus([CorpusDocument("seen-doc", "Fixed text")])
    unknown = RecordingAgent(BrowseCompDecision("Answer", ("seen-doc",), ("live-doc",)))
    with pytest.raises(ValueError, match="outside the fixed corpus: live-doc"):
        BrowseCompSystemAdapter(corpus, unknown).run([one_case()])

    uncaptured = RecordingAgent(BrowseCompDecision("Answer", (), ("seen-doc",)))
    with pytest.raises(ValueError, match="not recorded as retrieved: seen-doc"):
        BrowseCompSystemAdapter(corpus, uncaptured).run([one_case()])


def test_system_adapter_rejects_duplicate_ranked_retrievals() -> None:
    corpus = MemoryCorpus(
        [CorpusDocument("irrelevant", "Fixed text"), CorpusDocument("relevant", "Fixed text")]
    )
    duplicate = RecordingAgent(
        BrowseCompDecision("Answer", ("irrelevant", "irrelevant", "relevant"), ())
    )

    with pytest.raises(ValueError, match="retrieved_docids must not contain duplicate document ids"):
        BrowseCompSystemAdapter(corpus, duplicate).run([one_case()])


def test_prepare_script_reproduces_manifest_without_gold(tmp_path: Path) -> None:
    from scripts import prepare_browsecomp_plus

    cases_path, _ = fixtures()
    manifest = tmp_path / "manifest.json"
    prepare_browsecomp_plus.main(
        ["--source", str(cases_path), "--manifest", str(manifest), "--count", "2", "--seed", "fixed"]
    )
    prepare_browsecomp_plus.main(
        [
            "--source",
            str(cases_path),
            "--manifest",
            str(manifest),
            "--count",
            "2",
            "--seed",
            "fixed",
            "--check",
        ]
    )

    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["selection"]["case_count"] == 2
    assert payload["gold_fields_in_manifest"] is False
    assert "answer" not in payload["selection"]
    assert "docids" not in payload["selection"]
    assert payload["fixed_corpus"]["downloaded_by_this_script"] is False


def test_source_metadata_and_code_pin_the_same_revisions() -> None:
    from scripts import prepare_browsecomp_plus

    source_path = Path(__file__).parents[1] / "evaluation" / "browsecomp-plus" / "sources.json"
    sources = json.loads(source_path.read_text(encoding="utf-8"))

    assert prepare_browsecomp_plus.SOURCE_REVISION == sources["queries_and_judgments"]["revision"]
    assert prepare_browsecomp_plus.CORPUS_REVISION == sources["fixed_corpus"]["revision"]
    assert sources["queries_and_judgments"]["case_count"] == 830
    assert sources["fixed_corpus"]["document_count"] == 100195


def test_cli_is_explicit_that_the_result_is_not_official(capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.evaluate_browsecomp_plus import main

    cases_path, predictions_path = fixtures()
    main([str(cases_path), str(predictions_path), "--recall-at", "1", "3"])

    output = capsys.readouterr().out
    assert "Normalized exact-answer match: 66.7%" in output
    assert "Official BrowseComp-Plus score: not computed" in output
