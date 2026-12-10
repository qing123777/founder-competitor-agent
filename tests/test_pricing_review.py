from __future__ import annotations

import json
import urllib.error
from pathlib import Path

import pytest

from pricing_agent.pricing_review import (
    audit_cases,
    audit_document,
    load_draft_cases,
    review_packet,
)


def _write(path: Path, rows: list[dict]) -> Path:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def _row(case_id: str = "one", company_id: str = "vendor", url: str | None = "https://example.test"):
    return {
        "id": case_id,
        "review_status": "unconfirmed",
        "product_description": "An AI support agent",
        "target_company": {
            "id": company_id,
            "name": "Vendor",
            "pricing_url_hint": url,
            "pricing_unit_hint": None,
        },
        "evaluation_focus": ["citation_support"],
        "deployed_run_id": None,
        "reviewer": None,
        "reviewed_at": None,
        "confirmed_competitors": None,
        "confirmed_claims": None,
        "notes": "Unverified.",
    }


def test_loads_only_unique_unconfirmed_unanswered_cases(tmp_path: Path) -> None:
    path = _write(tmp_path / "cases.jsonl", [_row(), _row("two", "vendor-two", None)])
    cases = load_draft_cases(path)

    assert [case.id for case in cases] == ["one", "two"]
    assert cases[1].pricing_url_hint is None

    answered = _row()
    answered["reviewer"] = "someone"
    with pytest.raises(ValueError, match="reviewer must remain null"):
        load_draft_cases(_write(tmp_path / "answered.jsonl", [answered]))


def test_rejects_duplicate_ids_and_companies(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="duplicate case id"):
        load_draft_cases(_write(tmp_path / "ids.jsonl", [_row(), _row("one", "other")]))
    with pytest.raises(ValueError, match="duplicate target company"):
        load_draft_cases(_write(tmp_path / "companies.jsonl", [_row(), _row("two", "vendor")]))


def test_audit_and_packet_keep_missing_urls_as_discovery_work(tmp_path: Path) -> None:
    path = _write(tmp_path / "cases.jsonl", [_row(), _row("two", "vendor-two", None)])
    cases = load_draft_cases(path)
    results = audit_cases(
        cases,
        checker=lambda url: {
            "requested_url": url,
            "final_url": "https://example.test/pricing",
            "status_code": 200,
            "state": "redirected",
            "error": None,
        },
        workers=1,
    )
    audit = audit_document(path, cases, results)
    packet = review_packet(cases, results)

    assert audit["case_count"] == 2
    assert audit["state_counts"] == {"discovery_required": 1, "redirected": 1}
    assert audit["body_content_saved"] is False
    assert "Wave 1" in packet
    assert "discover in the app" in packet
    assert "routing metadata, never ground truth" in packet
    assert "Safe defaults" in packet
    assert "Case verdict" in packet


def test_url_audit_records_a_head_network_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    from pricing_agent.pricing_review import check_url

    def fail_head(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.URLError("DNS unavailable")

    monkeypatch.setattr("urllib.request.urlopen", fail_head)

    result = check_url("https://example.test/pricing")

    assert result["state"] == "network_error"
    assert result["requested_url"] == "https://example.test/pricing"
    assert result["error"] == "URLError: <urlopen error DNS unavailable>"
