from __future__ import annotations

import json
from pathlib import Path

import pytest

from pricing_agent.averitec import (
    AVeriTeCPrediction,
    load_predictions,
    load_references,
    score_diagnostics,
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
