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
    load_predictions,
    load_references,
    run_system_adapter,
    score_diagnostics,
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
        def verify(
            self, case: AVeriTeCInput, documents: Sequence[EvidenceDocument]
        ) -> VerifierDecision:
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
    assert {case["label"] for case in payload["cases"]} == {
        "Supported",
        "Refuted",
        "Not Enough Evidence",
        "Conflicting Evidence/Cherrypicking",
    }


def test_prepare_script_matches_checked_in_source_provenance() -> None:
    from scripts import prepare_averitec

    source_path = Path(__file__).parents[1] / "evaluation" / "averitec" / "sources.json"
    development = json.loads(source_path.read_text(encoding="utf-8"))["development_split"]

    assert prepare_averitec.SOURCE_REVISION == development["revision"]
    assert prepare_averitec.DEV_SHA256 == development["sha256"]
    assert prepare_averitec.DEV_CASES == development["case_count"]
