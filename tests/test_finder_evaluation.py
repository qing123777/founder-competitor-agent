from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from pricing_agent.finder_evaluation import (
    FinDERCase,
    FinDERDecision,
    FinDERDocument,
    FinDERInput,
    FinDERSystemAdapter,
    load_cases,
    load_judge_scores,
    load_predictions,
    score_offline,
    select_manifest,
    stratified_subset,
)


def fixture(name: str) -> Path:
    return Path(__file__).parents[1] / "evaluation" / "fixtures" / name


def test_scores_diagnostics_and_recorded_native_metrics() -> None:
    judges = load_judge_scores(fixture("finder_judge_scores_sample.json"))
    report = score_offline(
        load_cases(fixture("finder_sample.json")),
        load_predictions(fixture("finder_predictions_sample.json")),
        judge_scores=judges.scores,
        recall_at=(1, 2),
    )
    assert report["case_count"] == 3
    assert report["diagnostics"]["normalized_answer_exact_match"] == pytest.approx(2 / 3)
    assert report["diagnostics"]["exact_context_recall_at"] == {"1": pytest.approx(2 / 3), "2": 1.0}
    assert report["native_metrics"] == {
        "computed": True,
        "framework": "RAGAS LLM judge",
        "context_recall": 1.0,
        "context_precision": pytest.approx(5 / 6),
        "answer_correctness": pytest.approx(5 / 6),
        "faithfulness": pytest.approx(11 / 12),
    }
    assert judges.metadata["judge_model"] == "fixture-judge"


def test_does_not_claim_native_metrics_without_judge_scores() -> None:
    report = score_offline(
        load_cases(fixture("finder_sample.json")),
        load_predictions(fixture("finder_predictions_sample.json")),
    )
    assert report["native_metrics"] == {"computed": False, "framework": "RAGAS LLM judge"}


def test_loader_preserves_official_empty_answer_rows(tmp_path: Path) -> None:
    raw = json.loads(fixture("finder_sample.json").read_text(encoding="utf-8"))
    raw[0]["answer"] = ""
    path = tmp_path / "finder.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    assert load_cases(path)[0].answer == ""


class MemoryCorpus:
    def documents(self, case_id: str) -> Sequence[FinDERDocument]:
        return (FinDERDocument("doc-1", "Independently frozen filing paragraph."),)


class RecordingSystem:
    def __init__(self, document_id: str = "doc-1") -> None:
        self.document_id = document_id
        self.seen: list[tuple[FinDERInput, tuple[FinDERDocument, ...]]] = []

    def answer(self, case: FinDERInput, documents: Sequence[FinDERDocument]) -> FinDERDecision:
        self.seen.append((case, tuple(documents)))
        return FinDERDecision("A system answer.", (self.document_id,))


def test_adapter_hides_all_gold_fields() -> None:
    case = load_cases(fixture("finder_sample.json"))[0]
    system = RecordingSystem()
    prediction = FinDERSystemAdapter(MemoryCorpus(), system).run([case])[0]

    assert system.seen == [
        (
            FinDERInput(case.id, case.query),
            (FinDERDocument("doc-1", "Independently frozen filing paragraph."),),
        )
    ]
    assert prediction.retrieved_contexts == ("Independently frozen filing paragraph.",)
    assert not hasattr(system.seen[0][0], "answer")
    assert not hasattr(system.seen[0][0], "references")


def test_adapter_rejects_documents_outside_frozen_corpus() -> None:
    case = load_cases(fixture("finder_sample.json"))[0]
    with pytest.raises(ValueError, match="outside the frozen corpus"):
        FinDERSystemAdapter(MemoryCorpus(), RecordingSystem("invented")).run([case])


def test_subset_is_stratified_deterministic_and_input_order_independent() -> None:
    cases = [
        FinDERCase(
            id=f"{category}-{reasoning}-{index}",
            query="query",
            references=("evidence",),
            answer="answer",
            reasoning=reasoning,
            category=category,
            task_type="Qualitative",
        )
        for category in ("Financials", "Risk")
        for reasoning in (False, True)
        for index in range(4)
    ]
    selected = stratified_subset(cases, sample_size=8, seed="fixed")
    reversed_selected = stratified_subset(list(reversed(cases)), sample_size=8, seed="fixed")
    assert [case.id for case in selected] == [case.id for case in reversed_selected]
    assert {(case.category, case.reasoning) for case in selected} == {
        ("Financials", False),
        ("Financials", True),
        ("Risk", False),
        ("Risk", True),
    }


def test_manifest_selects_cases_in_frozen_order(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"cases": [{"_id": "risk-2"}, {"_id": "fin-1"}]}', encoding="utf-8")
    selected = select_manifest(load_cases(fixture("finder_sample.json")), manifest)
    assert [case.id for case in selected] == ["risk-2", "fin-1"]


def test_prepare_requires_local_data_and_records_pinned_provenance(tmp_path: Path) -> None:
    from scripts import prepare_finder

    source = fixture("finder_sample.json")
    original_count = prepare_finder.SOURCE_CASES
    prepare_finder.SOURCE_CASES = 3
    manifest = tmp_path / "manifest.json"
    try:
        prepare_finder.main(["--dataset", str(source), "--manifest", str(manifest), "--sample-size", "2"])
        prepare_finder.main(
            ["--dataset", str(source), "--manifest", str(manifest), "--sample-size", "2", "--check"]
        )
    finally:
        prepare_finder.SOURCE_CASES = original_count
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["source_revision"] == prepare_finder.SOURCE_REVISION
    assert payload["source_parquet_sha256"] == prepare_finder.SOURCE_PARQUET_SHA256
    assert payload["selection"]["case_count"] == 2
    assert payload["gold_fields_in_manifest"] is False
    assert all(set(case) == {"_id"} for case in payload["cases"])


def test_cli_emits_machine_readable_offline_report(capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.evaluate_finder import main

    main(
        [
            str(fixture("finder_sample.json")),
            str(fixture("finder_predictions_sample.json")),
            "--model",
            "fixture-model",
            "--model-revision",
            "fixture-revision",
            "--corpus-revision",
            "fixture-corpus-v1",
            "--corpus-sha256",
            "a" * 64,
        ]
    )
    report = json.loads(capsys.readouterr().out)
    assert report["schema_version"] == 1
    assert report["run_config"]["model"] == "fixture-model"
    assert report["provenance"]["corpus_revision"] == "fixture-corpus-v1"
    assert report["provenance"]["corpus_sha256"] == "a" * 64
    assert report["metrics"]["native_metrics"]["computed"] is False


def test_cli_manifest_subsets_full_predictions_and_judge_rows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts.evaluate_finder import main

    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "selection": {"seed": "fixture"},
                "gold_fields_in_manifest": False,
                "cases": [{"_id": "risk-2"}, {"_id": "fin-1"}],
            }
        ),
        encoding="utf-8",
    )
    main(
        [
            str(fixture("finder_sample.json")),
            str(fixture("finder_predictions_sample.json")),
            "--manifest",
            str(manifest),
            "--judge-scores",
            str(fixture("finder_judge_scores_sample.json")),
            "--model",
            "fixture-model",
            "--model-revision",
            "fixture-revision",
            "--corpus-revision",
            "fixture-corpus-v1",
            "--corpus-sha256",
            "b" * 64,
        ]
    )
    report = json.loads(capsys.readouterr().out)
    assert report["case_count"] == 2
    assert report["metrics"]["native_metrics"]["computed"] is True


def test_sources_match_preparation_constants() -> None:
    from scripts import prepare_finder

    sources = json.loads(
        (Path(__file__).parents[1] / "evaluation" / "finder" / "sources.json").read_text(encoding="utf-8")
    )
    assert sources["dataset"]["revision"] == prepare_finder.SOURCE_REVISION
    assert sources["dataset"]["data_file_sha256"] == prepare_finder.SOURCE_PARQUET_SHA256
    assert sources["dataset"]["case_count"] == prepare_finder.SOURCE_CASES
