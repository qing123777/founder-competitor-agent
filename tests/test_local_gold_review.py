from __future__ import annotations

import json
from pathlib import Path

from pricing_agent.evaluation import TRAP_KINDS, GoldenCase


def test_local_gold_review_keeps_real_answers_pending_and_every_fixture_valid() -> None:
    path = Path(__file__).parents[1] / "evaluation" / "drafts" / "local_gold_review.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    assert len(rows) == 9
    assert len({row["id"] for row in rows}) == len(rows)

    real = [row for row in rows if row["review_status"] == "pending_human_approval"]
    fixtures = [row for row in rows if row["review_status"] == "fixture_control"]
    assert len(real) == 3
    assert len(fixtures) == 6
    assert all(row["proposed_gold"]["page_kind"] == "real_saved_page" for row in real)
    assert all(row["proposed_gold"]["confirmed_by"] is None for row in real)

    fixture_cases = [GoldenCase.from_dict(row["proposed_gold"]) for row in fixtures]
    assert {case.trap_kind for case in fixture_cases if case.trap_kind is not None} == set(TRAP_KINDS)
    assert {case.id for case in fixture_cases if case.expected_label == "company-claimed"} == {
        "control-marketing-superlative"
    }

    by_id = {row["id"]: row["proposed_gold"] for row in real}
    assert by_id["real-chatfuel-business-s-annual"]["target_billing"] == "annual"
    assert by_id["real-tidio-starter-conversation"]["target_billing"] == "annual"
    assert by_id["real-tidio-starter-conversation"]["expected_unit_prices"] == {
        "Tidio|Starter|conversation|low": "0.66",
        "Tidio|Starter|conversation|high": "0.66",
    }
