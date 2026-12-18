from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from pricing_agent.finfact_evaluation import (
    ABSTAIN,
    FinFactCase,
    FinFactDecision,
    FinFactInput,
    FinFactPrediction,
    FinFactSystemAdapter,
    build_manifest,
    load_predictions,
    load_references,
    score_diagnostics,
    stratified_subset,
    write_predictions,
)


def fixture_path() -> Path:
    return Path(__file__).parents[1] / "evaluation" / "fixtures" / "finfact_references_sample.json"


def test_loads_native_labels_and_classifies_evidence_modes() -> None:
    cases = load_references(fixture_path())

    assert [case.label for case in cases] == ["true", "false", "NEI", "true", "false"]
    assert [case.evidence_mode for case in cases] == [
        "text",
        "text",
        "text",
        "image_only",
        "unavailable",
    ]
    assert len({case.id for case in cases}) == len(cases)


class RecordingVerifier:
    def __init__(self) -> None:
        self.seen: list[FinFactInput] = []

    def verify(self, case: FinFactInput) -> FinFactDecision:
        self.seen.append(case)
        if "Revenue" in case.claim:
            return FinFactDecision("true")
        if "no debt" in case.claim:
            return FinFactDecision("false")
        return FinFactDecision("NEI")


def test_adapter_hides_gold_fields_and_safely_abstains_without_text() -> None:
    cases = load_references(fixture_path())
    verifier = RecordingVerifier()

    predictions = FinFactSystemAdapter(verifier).run(cases)

    assert len(verifier.seen) == 3
    assert [item.id for item in verifier.seen] == [case.id for case in cases[:3]]
    assert not hasattr(verifier.seen[0], "label")
    assert not hasattr(verifier.seen[0], "justification")
    assert not hasattr(verifier.seen[0], "sci_digest")
    assert [prediction.label for prediction in predictions] == [
        "true",
        "false",
        "NEI",
        ABSTAIN,
        ABSTAIN,
    ]


def test_scores_native_text_labels_and_separate_abstention_metrics() -> None:
    cases = load_references(fixture_path())
    predictions = FinFactSystemAdapter(RecordingVerifier()).run(cases)

    report = score_diagnostics(cases, predictions)

    assert report["native_label_accuracy"] == 1.0
    assert report["native_label_macro_f1"] == 1.0
    assert report["text_answer_coverage"] == 1.0
    assert report["image_only_safe_abstention_rate"] == 1.0
    assert report["unavailable_safe_abstention_rate"] == 1.0
    assert report["official_score_computed"] is False
    assert report["multimodal_score_computed"] is False


def test_abstention_on_text_reduces_coverage_and_native_recall() -> None:
    cases = load_references(fixture_path())
    predictions = [FinFactPrediction(case_id=case.id, label=ABSTAIN) for case in cases]

    report = score_diagnostics(cases, predictions)

    assert report["text_answer_coverage"] == 0.0
    assert report["native_label_accuracy"] == 0.0
    assert report["native_label_macro_f1"] == 0.0
    assert report["image_only_safe_abstention_rate"] == 1.0


def test_requires_exactly_one_prediction_per_case() -> None:
    cases = load_references(fixture_path())
    predictions = FinFactSystemAdapter(RecordingVerifier()).run(cases)

    with pytest.raises(ValueError, match="missing predictions"):
        score_diagnostics(cases, predictions[:-1])
    with pytest.raises(ValueError, match="prediction ids must be unique"):
        score_diagnostics(cases, [*predictions, predictions[0]])


def test_prediction_round_trip_refuses_overwrite(tmp_path: Path) -> None:
    cases = load_references(fixture_path())
    predictions = FinFactSystemAdapter(RecordingVerifier()).run(cases)
    output = tmp_path / "predictions.json"

    write_predictions(output, predictions)

    assert load_predictions(output) == predictions
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_predictions(output, predictions)


def test_subset_and_manifest_are_balanced_and_input_order_independent() -> None:
    cases = load_references(fixture_path())

    selected = stratified_subset(cases, per_label=1, image_only=1, unavailable=1, seed="fixed")
    reversed_selected = stratified_subset(
        list(reversed(cases)), per_label=1, image_only=1, unavailable=1, seed="fixed"
    )
    manifest = build_manifest(
        cases,
        source_sha256="fixture-sha",
        source_revision="fixture-revision",
        per_label=1,
        image_only=1,
        unavailable=1,
        seed="fixed",
    )

    assert [case.id for case in selected] == [case.id for case in reversed_selected]
    assert [case.evidence_mode for case in selected] == [
        "text",
        "text",
        "text",
        "image_only",
        "unavailable",
    ]
    selection = cast(dict[str, object], manifest["selection"])
    manifest_cases = cast(list[dict[str, str]], manifest["cases"])
    assert selection["case_count"] == 5
    assert manifest["gold_fields_in_manifest"] is False
    assert all(set(case) == {"case_id"} for case in manifest_cases)
    assert cast(dict[str, int], selection["strata"])["text/true"] == 1


def test_prepare_script_requires_explicit_pinned_input_and_reproduces_manifest(tmp_path: Path) -> None:
    from scripts import prepare_finfact

    with pytest.raises(ValueError, match="never downloaded"):
        prepare_finfact.validate_dataset(tmp_path / "missing.json")

    original_cases = prepare_finfact.SOURCE_CASES
    original_sha = prepare_finfact.SOURCE_SHA256
    prepare_finfact.SOURCE_CASES = 5
    prepare_finfact.SOURCE_SHA256 = prepare_finfact.file_sha256(fixture_path())
    manifest = tmp_path / "manifest.json"
    try:
        cases = prepare_finfact.validate_dataset(fixture_path())
        expected = build_manifest(
            cases,
            source_sha256=prepare_finfact.SOURCE_SHA256,
            source_revision=prepare_finfact.SOURCE_REVISION,
            per_label=1,
            image_only=1,
            unavailable=1,
        )
        manifest.write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")
    finally:
        prepare_finfact.SOURCE_CASES = original_cases
        prepare_finfact.SOURCE_SHA256 = original_sha

    assert json.loads(manifest.read_text(encoding="utf-8"))["selection"]["case_count"] == 5


def test_prepare_script_accepts_a_smaller_deadline_subset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import prepare_finfact

    monkeypatch.setattr(prepare_finfact, "SOURCE_CASES", 5)
    monkeypatch.setattr(prepare_finfact, "SOURCE_SHA256", prepare_finfact.file_sha256(fixture_path()))
    manifest = tmp_path / "minimal.json"

    prepare_finfact.main(
        [
            "--dataset",
            str(fixture_path()),
            "--manifest",
            str(manifest),
            "--per-label",
            "1",
            "--image-only",
            "1",
            "--unavailable",
            "1",
        ]
    )

    selection = json.loads(manifest.read_text(encoding="utf-8"))["selection"]
    assert selection["case_count"] == 5
    assert selection["text_cases_per_native_label"] == 1


def test_source_metadata_matches_prepare_constants() -> None:
    from scripts import prepare_finfact

    source_path = Path(__file__).parents[1] / "evaluation" / "finfact" / "sources.json"
    source = json.loads(source_path.read_text(encoding="utf-8"))

    assert source["license"] == "MIT"
    assert prepare_finfact.SOURCE_REVISION == source["dataset"]["revision"]
    assert prepare_finfact.SOURCE_SHA256 == source["dataset"]["sha256"]
    assert prepare_finfact.SOURCE_CASES == source["dataset"]["case_count"]


def test_cli_states_that_no_official_or_multimodal_score_is_computed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts.evaluate_finfact import main

    cases = load_references(fixture_path())
    predictions_path = tmp_path / "predictions.json"
    write_predictions(predictions_path, FinFactSystemAdapter(RecordingVerifier()).run(cases))

    main([str(fixture_path()), str(predictions_path)])

    output = capsys.readouterr().out
    assert "Native-label Macro-F1 (text only): 100.0%" in output
    assert "Image-only safe abstention: 1/1 (100.0%)" in output
    assert "Official or multimodal Fin-Fact score: not computed" in output


def test_held_out_subset_skips_the_development_cases_of_each_label() -> None:
    cases = [
        FinFactCase.from_dict(
            {
                "claim": f"Claim {label} {n}.",
                "label": label,
                "url": f"https://{label}-{n}.test",
                "evidence": [{"sentence": "Some evidence.", "hrefs": []}],
                "image_data": [],
            }
        )
        for label in ("true", "false", "NEI")
        for n in range(4)
    ]

    development = stratified_subset(cases, per_label=1, image_only=0, unavailable=0, seed="fixed")
    held_out = stratified_subset(
        cases, per_label=2, image_only=0, unavailable=0, seed="fixed", skip_per_label=1
    )
    first_three = stratified_subset(cases, per_label=3, image_only=0, unavailable=0, seed="fixed")

    assert not {c.id for c in development} & {c.id for c in held_out}
    assert {c.id for c in development} | {c.id for c in held_out} == {c.id for c in first_three}
    manifest = build_manifest(
        cases,
        source_sha256="sha",
        source_revision="rev",
        per_label=2,
        image_only=0,
        unavailable=0,
        seed="fixed",
        skip_per_label=1,
    )
    selection = cast(dict[str, object], manifest["selection"])
    assert selection["skipped_text_cases_per_native_label"] == 1
    assert "skipped_text_cases_per_native_label" not in cast(
        dict[str, object],
        build_manifest(
            cases,
            source_sha256="sha",
            source_revision="rev",
            per_label=1,
            image_only=0,
            unavailable=0,
            seed="fixed",
        )["selection"],
    )
