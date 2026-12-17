from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from pricing_agent.averitec import (
    AVeriTeCCase,
    AVeriTeCInput,
    AVeriTeCPrediction,
    AVeriTeCSystemAdapter,
    EvidenceDocument,
    VerifierDecision,
    align_native_predictions,
    load_predictions,
    load_references,
    run_system_adapter,
    score_diagnostics,
    select_manifest,
    stratified_subset,
    write_official_predictions,
)


def fixtures() -> tuple[Path, Path]:
    root = Path(__file__).parents[1] / "evaluation" / "fixtures"
    return root / "averitec_dev_sample.json", root / "averitec_predictions_sample.json"


def test_scores_native_verdicts_and_exact_url_retrieval() -> None:
    references_path, predictions_path = fixtures()
    report = score_diagnostics(
        load_references(references_path), load_predictions(predictions_path), recall_at=(1, 2)
    )

    assert report["case_count"] == 4
    assert report["verdict_accuracy"] == 1.0
    assert report["verdict_macro_f1"] == 1.0
    assert report["exact_url_recall_at"] == {"1": pytest.approx(5 / 6), "2": 1.0}
    assert report["official_score_computed"] is False


def test_refuses_incomplete_prediction_files(tmp_path: Path) -> None:
    references_path, predictions_path = fixtures()
    predictions = load_predictions(predictions_path)[:-1]

    with pytest.raises(ValueError, match="missing predictions: conflict"):
        score_diagnostics(load_references(references_path), predictions)


def test_writes_only_fields_accepted_by_the_upstream_scorer(tmp_path: Path) -> None:
    prediction = AVeriTeCPrediction.from_dict(
        {
            "claim_id": "one",
            "label": "Supported",
            "questions": [],
            "justification": "Supported by the saved page.",
            "retrieved_source_urls": ["https://example.test"],
        },
        0,
    )
    output = tmp_path / "official.json"

    write_official_predictions(output, [prediction])

    assert json.loads(output.read_text(encoding="utf-8")) == [
        {"label": "Supported", "questions": [], "justification": "Supported by the saved page."}
    ]
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_official_predictions(output, [prediction])


def test_cli_reports_that_the_official_score_is_separate(capsys: pytest.CaptureFixture[str]) -> None:
    references_path, predictions_path = fixtures()
    from scripts.evaluate_averitec import main

    main([str(references_path), str(predictions_path)])

    output = capsys.readouterr().out
    assert "Verdict Macro-F1: 100.0%" in output
    assert "Official AVeriTeC score: not computed" in output


def test_manifest_selection_is_exact_ordered_and_json_report_is_attributable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    references_path, predictions_path = fixtures()
    cases = load_references(references_path)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "source_revision": "fixture-source",
                "source_sha256": "fixture-sha",
                "fixed_corpus": {"revision": "fixture-corpus", "sha256": "fixture-corpus-sha"},
                "selection": {"seed": "fixture-seed"},
                "cases": [{"claim_id": cases[1].id}, {"claim_id": cases[0].id}],
                "gold_fields_in_manifest": False,
            }
        ),
        encoding="utf-8",
    )
    assert [case.id for case in select_manifest(cases, manifest)] == [cases[1].id, cases[0].id]

    native_predictions = tmp_path / "full-native-predictions.json"
    write_official_predictions(native_predictions, load_predictions(predictions_path))

    from scripts.evaluate_averitec import main

    main(
        [
            str(references_path),
            str(native_predictions),
            "--manifest",
            str(manifest),
            "--json",
            "--model",
            "fixture-model",
            "--model-revision",
            "fixture-revision",
        ]
    )
    report = json.loads(capsys.readouterr().out)
    assert report["schema_version"] == 1
    assert report["case_count"] == 2
    assert report["provenance"]["subset_seed"] == "fixture-seed"
    assert report["provenance"]["corpus_revision"] == "fixture-corpus"
    assert report["provenance"]["corpus_sha256"] == "fixture-corpus-sha"
    assert report["run_config"]["model"] == "fixture-model"


def test_manifest_scores_a_native_subset_file_in_manifest_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    references_path, predictions_path = fixtures()
    references = load_references(references_path)
    predictions = load_predictions(predictions_path)
    by_id = {prediction.id: prediction for prediction in predictions}
    selected = [references[3], references[0]]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "selection": {"seed": "fixture-seed"},
                "cases": [{"claim_id": case.id} for case in selected],
                "gold_fields_in_manifest": False,
            }
        ),
        encoding="utf-8",
    )
    native_predictions = tmp_path / "subset-native-predictions.json"
    write_official_predictions(native_predictions, [by_id[case.id] for case in selected])

    from scripts.evaluate_averitec import main

    main([str(references_path), str(native_predictions), "--manifest", str(manifest)])

    output = capsys.readouterr().out
    assert "Cases: 2" in output
    assert "Verdict Macro-F1: 50.0%" in output


def test_native_prediction_alignment_rejects_a_wrong_length() -> None:
    references_path, predictions_path = fixtures()
    with pytest.raises(ValueError, match="native prediction count 3 does not match reference count 4"):
        align_native_predictions(load_references(references_path), load_predictions(predictions_path)[:-1])


class MemoryStore:
    def __init__(self, documents: dict[str, tuple[EvidenceDocument, ...]]) -> None:
        self.by_case = documents

    def documents(self, case_id: str) -> tuple[EvidenceDocument, ...]:
        return self.by_case[case_id]


class RecordingVerifier:
    def __init__(self, source_url: str) -> None:
        self.source_url = source_url
        self.seen: list[tuple[AVeriTeCInput, tuple[EvidenceDocument, ...]]] = []

    def verify(self, case: AVeriTeCInput, documents: Sequence[EvidenceDocument]) -> VerifierDecision:
        self.seen.append((case, tuple(documents)))
        return VerifierDecision(
            label="Supported",
            questions=(
                {
                    "question": "What does the frozen page say?",
                    "answers": [{"answer": "It supports the claim.", "source_url": self.source_url}],
                },
            ),
            justification="The supplied evidence supports the claim.",
        )


def one_case() -> AVeriTeCCase:
    return AVeriTeCCase.from_dict(
        {
            "claim_id": "case-1",
            "claim": "A claim to verify.",
            "label": "Refuted",
            "questions": [
                {
                    "question": "Gold question that must stay hidden",
                    "answers": [{"answer": "Gold answer", "source_url": "https://gold.invalid"}],
                }
            ],
        },
        0,
    )


def test_system_adapter_hides_gold_fields_and_writes_native_predictions(tmp_path: Path) -> None:
    document = EvidenceDocument(url="https://frozen.test/page", text="Saved evidence")
    verifier = RecordingVerifier(document.url)
    adapter = AVeriTeCSystemAdapter(MemoryStore({"case-1": (document,)}), verifier)
    output = tmp_path / "predictions.json"

    predictions = run_system_adapter([one_case()], adapter, output)

    assert verifier.seen == [(AVeriTeCInput(id="case-1", claim="A claim to verify."), (document,))]
    assert predictions[0].label == "Supported"
    assert predictions[0].retrieved_source_urls == (document.url,)
    assert json.loads(output.read_text(encoding="utf-8")) == [predictions[0].official_dict()]


def test_system_adapter_rejects_a_citation_outside_the_frozen_store() -> None:
    document = EvidenceDocument(url="https://frozen.test/page", text="Saved evidence")
    verifier = RecordingVerifier("https://live-or-invented.test/page")
    adapter = AVeriTeCSystemAdapter(MemoryStore({"case-1": (document,)}), verifier)

    with pytest.raises(ValueError, match="outside the frozen knowledge store"):
        adapter.run([one_case()])


def test_system_adapter_rejects_qa_that_would_crash_the_official_scorer() -> None:
    class MalformedVerifier:
        def verify(self, case: AVeriTeCInput, documents: Sequence[EvidenceDocument]) -> VerifierDecision:
            return VerifierDecision(
                label="Supported",
                questions=({"answers": [{"source_url": documents[0].url}]},),
            )

    document = EvidenceDocument(url="https://frozen.test/page", text="Saved evidence")
    adapter = AVeriTeCSystemAdapter(
        MemoryStore({"case-1": (document,)}),
        MalformedVerifier(),
    )

    with pytest.raises(ValueError, match="non-empty question text"):
        adapter.run([one_case()])


def test_stratified_subset_is_balanced_and_input_order_independent() -> None:
    labels = (
        "Supported",
        "Refuted",
        "Not Enough Evidence",
        "Conflicting Evidence/Cherrypicking",
    )
    cases = [
        AVeriTeCCase(
            id=f"{label}-{index}",
            claim=f"Claim {index}",
            label=label,
            questions=(),
            source_urls=(),
        )
        for label in labels
        for index in range(3)
    ]

    selected = stratified_subset(cases, per_verdict=2, seed="fixed")
    reversed_selected = stratified_subset(list(reversed(cases)), per_verdict=2, seed="fixed")

    assert [case.id for case in selected] == [case.id for case in reversed_selected]
    assert {label: sum(case.label == label for case in selected) for label in labels} == {
        label: 2 for label in labels
    }


def test_prepare_script_validates_pinned_sample_and_reproduces_manifest(tmp_path: Path) -> None:
    from scripts import prepare_averitec

    references_path, _ = fixtures()
    original_cases = prepare_averitec.DEV_CASES
    original_sha = prepare_averitec.DEV_SHA256
    original_per_verdict = prepare_averitec.SUBSET_PER_VERDICT
    prepare_averitec.DEV_CASES = 4
    prepare_averitec.DEV_SHA256 = prepare_averitec.file_sha256(references_path)
    prepare_averitec.SUBSET_PER_VERDICT = 1
    manifest = tmp_path / "manifest.json"
    try:
        prepare_averitec.main(["--references", str(references_path), "--manifest", str(manifest)])
        prepare_averitec.main(["--references", str(references_path), "--manifest", str(manifest), "--check"])
    finally:
        prepare_averitec.DEV_CASES = original_cases
        prepare_averitec.DEV_SHA256 = original_sha
        prepare_averitec.SUBSET_PER_VERDICT = original_per_verdict

    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["selection"]["case_count"] == 4
    assert set(payload["selection"]["strata"]) == {
        "Supported",
        "Refuted",
        "Not Enough Evidence",
        "Conflicting Evidence/Cherrypicking",
    }
    assert payload["gold_fields_in_manifest"] is False
    assert payload["fixed_corpus"] == {
        "revision": prepare_averitec.CORPUS_REVISION,
        "sha256": prepare_averitec.CORPUS_SHA256,
    }
    assert all(set(case) == {"claim_id"} for case in payload["cases"])


def test_prepare_script_matches_checked_in_source_provenance() -> None:
    from scripts import prepare_averitec

    source_path = Path(__file__).parents[1] / "evaluation" / "averitec" / "sources.json"
    sources = json.loads(source_path.read_text(encoding="utf-8"))
    development = sources["development_split"]
    corpus = sources["frozen_development_knowledge_store"]

    assert prepare_averitec.SOURCE_REVISION == development["revision"]
    assert prepare_averitec.DEV_SHA256 == development["sha256"]
    assert prepare_averitec.DEV_CASES == development["case_count"]
    assert prepare_averitec.CORPUS_REVISION == corpus["revision"]
    assert prepare_averitec.CORPUS_SHA256 == corpus["lfs_sha256"]
