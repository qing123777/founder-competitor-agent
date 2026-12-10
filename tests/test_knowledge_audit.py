from __future__ import annotations

import copy

import pytest

from pricing_agent.knowledge_audit import prepare_audit, render_worksheet, validate_prepared_audit


def seed() -> dict:
    companies = []
    for index in range(4):
        companies.append(
            {
                "id": f"c{index}",
                "name": f"Company {index}",
                "facts": [
                    {
                        "field": "what_it_does",
                        "value": f"Does {index}",
                        "source_url": f"https://c{index}.test/about",
                        "source_date": "2026-12-01",
                        "quote": f"Does {index}",
                    },
                    {
                        "field": "website",
                        "value": f"https://c{index}.test",
                        "source_url": f"https://c{index}.test/about",
                        "source_date": "2026-12-01",
                        "quote": "",
                    },
                ],
                "tags": [
                    {
                        "kind": "does",
                        "value": f"task-{index}",
                        "source_url": f"https://c{index}.test/about",
                        "source_date": "2026-12-01",
                        "quote": f"Does {index}",
                    }
                ],
            }
        )
    return {"companies": companies}


def test_sample_is_deterministic_unique_and_independent_of_seed_order() -> None:
    original = seed()
    reversed_seed = {"companies": list(reversed(original["companies"]))}

    first = prepare_audit(original, count=6, sample_seed="fixed")
    second = prepare_audit(reversed_seed, count=6, sample_seed="fixed")

    assert first["rows"] == second["rows"]
    assert len({row["audit_id"] for row in first["rows"]}) == 6
    assert {row["row_type"] for row in first["rows"]} == {"fact", "tag"}


def test_prepared_sample_leaves_human_judgment_blank_and_worksheet_says_so() -> None:
    audit = prepare_audit(seed(), count=4)

    validate_prepared_audit(audit)
    assert all(row["matches_source"] is None for row in audit["rows"])
    worksheet = render_worksheet(audit)
    assert "prepared, not reviewed" in worksheet
    assert "Automation only recommends a route" in worksheet
    assert "Automated suggestion" in worksheet
    assert worksheet.count("[ ] matches source") == 4
    assert worksheet.count("[TEAM INPUT]") == 12


def test_validator_rejects_a_pretended_human_result() -> None:
    audit = prepare_audit(seed(), count=3)
    changed = copy.deepcopy(audit)
    changed["rows"][0]["matches_source"] = True

    with pytest.raises(ValueError, match="human review field blank"):
        validate_prepared_audit(changed)


def test_suggestions_fast_track_only_objective_text_or_url_matches() -> None:
    audit = prepare_audit(seed(), count=12)
    by_field = {row["field"]: row for row in audit["rows"] if row["company_id"] == "c0"}

    assert by_field["what_it_does"]["review_priority"] == "fast_track"
    assert by_field["website"]["review_priority"] == "fast_track"
    assert by_field["does"]["review_priority"] == "exception"
    assert all(row["matches_source"] is None for row in audit["rows"])
