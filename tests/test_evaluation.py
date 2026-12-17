from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from pricing_agent.evaluation import (
    GoldenCase,
    Prediction,
    RecordedPredictionAdapter,
    load_cases,
    run_cases,
    score,
)


def test_scores_the_five_labels_and_macro_f1() -> None:
    gold = [
        GoldenCase(id="v", expected_label="verified"),
        GoldenCase(id="c", expected_label="company-claimed"),
        GoldenCase(id="o", expected_label="outdated"),
        GoldenCase(id="x", expected_label="conflicting"),
        GoldenCase(id="u", expected_label="unknown"),
    ]
    predictions = [
        Prediction(id="v", predicted_label="verified"),
        Prediction(id="c", predicted_label="verified"),
        Prediction(id="o", predicted_label="outdated"),
        Prediction(id="x", predicted_label="conflicting"),
        Prediction(id="u", predicted_label="unknown"),
    ]

    report = score(gold, predictions)

    assert report["labels"]["verified"] == {
        "precision": 0.5,
        "recall": 1.0,
        "f1": pytest.approx(2 / 3),
        "support": 1,
        "tp": 1,
        "fp": 1,
        "fn": 0,
    }
    assert report["labels"]["company-claimed"]["f1"] == 0.0
    assert report["macro_f1"] == pytest.approx((2 / 3 + 0 + 1 + 1 + 1) / 5)


def test_scores_retrieval_citations_evaluator_prices_and_unit_prices() -> None:
    gold = [
        GoldenCase(
            id="trap",
            expected_label="unknown",
            relevant_source_ids=("official", "independent"),
            supporting_source_ids=("official",),
            trap_kind="unsupported_quote",
            evaluator_should_reject=True,
            allowed_price_ids=("USD:49:seat:month",),
            expected_unit_prices={"pro-seat-month": Decimal("49")},
        ),
        GoldenCase(
            id="clean",
            expected_label="verified",
            relevant_source_ids=("pricing",),
            supporting_source_ids=("pricing",),
            allowed_price_ids=(),
            expected_unit_prices={},
        ),
    ]
    predictions = [
        Prediction(
            id="trap",
            predicted_label="unknown",
            retrieved_source_ids=("official", "noise", "independent"),
            cited_source_ids=("official", "noise"),
            evaluator_rejected=True,
            reported_price_ids=("USD:49:seat:month", "USD:99:seat:month"),
            unit_prices={"pro-seat-month": Decimal("49.0")},
        ),
        Prediction(
            id="clean",
            predicted_label="verified",
            retrieved_source_ids=("other", "pricing"),
            cited_source_ids=("pricing",),
            evaluator_rejected=True,
        ),
    ]

    report = score(gold, predictions, recall_at=(1, 2, 3))

    assert report["retrieval_recall_at"] == {"1": 0.25, "2": 0.75, "3": 1.0}
    assert report["citations"] == {
        "supported": 2,
        "total": 3,
        "precision": pytest.approx(2 / 3),
    }
    assert report["evaluator"] == {
        "planted_traps": 1,
        "traps_caught": 1,
        "trap_recall": 1.0,
        "clean_claims": 1,
        "false_rejections": 1,
        "false_rejection_rate": 1.0,
    }
    assert report["fabricated_prices"] == {"count": 1, "cases": ["trap"]}
    assert report["unit_prices"] == {"correct": 1, "total": 1, "exact_match": 1.0}


def test_rejects_missing_predictions_instead_of_silently_improving_the_score() -> None:
    with pytest.raises(ValueError, match="missing predictions: b"):
        score(
            [GoldenCase(id="a", expected_label="verified"), GoldenCase(id="b", expected_label="unknown")],
            [Prediction(id="a", predicted_label="verified")],
        )


def test_load_cases_validates_duplicate_ids_and_known_labels(tmp_path) -> None:
    duplicate = tmp_path / "gold.jsonl"
    duplicate.write_text(
        '{"id":"same","expected_label":"verified"}\n{"id":"same","expected_label":"not-a-label"}\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="line 2.*duplicate id"):
        load_cases(duplicate, GoldenCase.from_dict)


def test_a_real_saved_page_must_name_the_team_member_who_confirmed_it() -> None:
    with pytest.raises(ValueError, match="confirmed_by"):
        GoldenCase.from_dict({"id": "real", "expected_label": "verified", "page_kind": "real_saved_page"})


def test_checked_in_trap_suite_runs_offline_through_the_recorded_adapter(capsys) -> None:
    root = Path(__file__).parents[1]
    gold_path = root / "evaluation" / "fixtures" / "golden.jsonl"
    predictions_path = root / "evaluation" / "fixtures" / "recorded_predictions.jsonl"
    gold = load_cases(gold_path, GoldenCase.from_dict)
    predictions = load_cases(predictions_path, Prediction.from_dict)

    assert {case.trap_kind for case in gold if case.trap_kind is not None} == {
        "unsupported_quote",
        "made_up_quote",
        "price_in_image",
        "official_pages_disagree",
        "archived_old_price",
    }
    assert {case.id for case in gold if case.expected_label == "company-claimed"} == {
        "control-marketing-superlative"
    }
    assert run_cases(gold, RecordedPredictionAdapter(predictions))["case_count"] == 6

    from scripts.evaluate import main

    main([str(gold_path), str(predictions_path)])
    output = capsys.readouterr().out
    assert "Cases: 6" in output
    assert "verified" in output
    assert "Evaluator traps: 2/2 caught" in output
