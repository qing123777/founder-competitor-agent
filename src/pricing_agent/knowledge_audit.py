"""Prepare a reproducible random-looking sample for the human knowledge-base audit."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from urllib.parse import urlsplit

SAMPLE_SEED = "knowledge-audit-2026-12-10"


def review_suggestion(row: Mapping[str, object]) -> dict[str, str]:
    """Suggest a review route without pretending that automation verified the source."""
    value = str(row.get("value") or "").strip()
    quote = str(row.get("quote") or "").strip()
    field = str(row.get("field") or "")
    source_url = str(row.get("source_url") or "")
    if quote and _words(value) and _words(value) in _words(quote):
        return {
            "suggested_verdict": "likely_matches",
            "suggestion_confidence": "high",
            "review_priority": "fast_track",
            "suggestion_reason": "The normalized stored value appears directly in the stored quote.",
        }
    if not quote and field == "pricing_page" and _same_url(value, source_url):
        return {
            "suggested_verdict": "likely_matches",
            "suggestion_confidence": "high",
            "review_priority": "fast_track",
            "suggestion_reason": "The stored pricing-page URL is the source URL.",
        }
    if not quote and field == "website" and _origin(value) == _origin(source_url):
        return {
            "suggested_verdict": "likely_matches",
            "suggestion_confidence": "medium",
            "review_priority": "fast_track",
            "suggestion_reason": "The stored website and source page share the same origin.",
        }
    return {
        "suggested_verdict": "needs_judgment",
        "suggestion_confidence": "low",
        "review_priority": "exception",
        "suggestion_reason": "The stored evidence needs a semantic or live-page check.",
    }


def prepare_audit(seed: Mapping[str, object], *, count: int = 20, sample_seed: str = SAMPLE_SEED) -> dict:
    """Select knowledge rows by a seeded hash ranking, independent of file order or Python version."""
    rows = _rows(seed)
    if count < 1 or count > len(rows):
        raise ValueError(f"count must be between 1 and {len(rows)}")
    chosen = sorted(rows, key=lambda row: _rank(sample_seed, row))[:count]
    prepared = []
    for row in chosen:
        key = _key(row)
        prepared.append(
            {
                "audit_id": hashlib.sha256(key.encode()).hexdigest()[:12],
                **row,
                **review_suggestion(row),
                "matches_source": None,
                "reviewer": None,
                "reviewed_at": None,
                "notes": None,
            }
        )
    source_bytes = json.dumps(seed, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {
        "status": "prepared_not_reviewed",
        "about": "Deterministic 20-row sample for a team member to verify against source pages.",
        "sample_method": "lowest SHA-256(sample_seed + canonical row key)",
        "sample_seed": sample_seed,
        "source_seed_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "count": count,
        "rows": prepared,
    }


def validate_prepared_audit(audit: Mapping[str, object]) -> None:
    """Refuse a malformed sample or one that pretends the human review already happened."""
    raw_rows = audit.get("rows")
    if not isinstance(raw_rows, list) or len(raw_rows) != audit.get("count"):
        raise ValueError("audit row count does not match")
    ids: set[str] = set()
    keys: set[str] = set()
    for index, raw in enumerate(raw_rows, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"audit row {index} is not an object")
        missing = [
            field
            for field in (
                "audit_id",
                "company_id",
                "company_name",
                "row_type",
                "field",
                "value",
                "source_url",
            )
            if not raw.get(field)
        ]
        if missing:
            raise ValueError(f"audit row {index} is missing {', '.join(missing)}")
        audit_id = str(raw["audit_id"])
        key = _key(raw)
        if audit_id in ids or key in keys:
            raise ValueError("audit rows must be unique")
        ids.add(audit_id)
        keys.add(key)
        if any(
            raw.get(field) is not None for field in ("matches_source", "reviewer", "reviewed_at", "notes")
        ):
            raise ValueError("prepared audit must leave every human review field blank")


def render_worksheet(audit: Mapping[str, object]) -> str:
    """Render the prepared sample as a human-fillable Markdown worksheet."""
    validate_prepared_audit(audit)
    rows = audit["rows"]
    assert isinstance(rows, list)
    exceptions = [row for row in rows if row["review_priority"] == "exception"]
    fast_track = [row for row in rows if row["review_priority"] == "fast_track"]
    lines = [
        "# Knowledge-base audit worksheet",
        "",
        "Status: **prepared, not reviewed**. These rows are a reproducible sample, not verified results.",
        "",
        f"Sample seed: `{audit['sample_seed']}`",
        f"Source seed SHA-256: `{audit['source_seed_sha256']}`",
        f"Rows: {audit['count']}",
        "",
        f"Triage: **{len(exceptions)} exceptions first**, then {len(fast_track)} fast-track suggestions.",
        "Automation only recommends a route; it never fills the human verdict.",
        "Safe default: choose cannot verify when a page or statement is ambiguous. Notes are required only",
        "for a disagreement with the suggestion, a mismatch, or an inaccessible source.",
        "",
    ]
    ordered = exceptions + fast_track
    for number, raw in enumerate(ordered, start=1):
        assert isinstance(raw, dict)
        quote = str(raw.get("quote") or "(no quote stored; verify the field/value directly)")
        lines.extend(
            [
                f"## {number}. {raw['company_name']} — {raw['row_type']} `{raw['field']}`",
                "",
                f"- Audit ID: `{raw['audit_id']}`",
                f"- Company ID: `{raw['company_id']}`",
                f"- Stored value: {raw['value']}",
                f"- Source: {raw['source_url']}",
                f"- Source date: {raw.get('source_date') or '(missing)'}",
                f"- Stored quote: {quote}",
                f"- Automated suggestion: **{raw['suggested_verdict']}** "
                f"({raw['suggestion_confidence']} confidence; {raw['review_priority']})",
                f"- Why: {raw['suggestion_reason']}",
                "- Verdict: [ ] matches source  [ ] does not match  [ ] cannot verify",
                "- Reviewer GitHub name: `[TEAM INPUT]`",
                "- Reviewed at (date/timezone): `[TEAM INPUT]`",
                "- Notes: `[TEAM INPUT]`",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def _rows(seed: Mapping[str, object]) -> list[dict[str, str]]:
    companies = seed.get("companies")
    if not isinstance(companies, list):
        raise ValueError("seed must contain a companies list")
    rows: list[dict[str, str]] = []
    for company in companies:
        if not isinstance(company, dict) or not company.get("id") or not company.get("name"):
            raise ValueError("every company needs an id and name")
        for row_type, field_name in (("fact", "field"), ("tag", "kind")):
            raw_rows = company.get(f"{row_type}s")
            if not isinstance(raw_rows, list):
                raise ValueError(f"{company['id']}: {row_type}s must be a list")
            for raw in raw_rows:
                if not isinstance(raw, dict):
                    raise ValueError(f"{company['id']}: {row_type} is not an object")
                required = (field_name, "value", "source_url", "source_date")
                if any(not raw.get(name) for name in required):
                    raise ValueError(f"{company['id']}: {row_type} is missing a required field")
                rows.append(
                    {
                        "company_id": str(company["id"]),
                        "company_name": str(company["name"]),
                        "row_type": row_type,
                        "field": str(raw[field_name]),
                        "value": str(raw["value"]),
                        "source_url": str(raw["source_url"]),
                        "source_date": str(raw["source_date"]),
                        "quote": str(raw.get("quote") or ""),
                    }
                )
    if not rows:
        raise ValueError("seed has no knowledge rows")
    return sorted(rows, key=_key)


def _key(row: Mapping[str, object]) -> str:
    return "\0".join(
        str(row.get(field) or "")
        for field in ("company_id", "row_type", "field", "value", "source_url", "source_date")
    )


def _rank(sample_seed: str, row: Mapping[str, object]) -> bytes:
    return hashlib.sha256(f"{sample_seed}\0{_key(row)}".encode()).digest()


def _words(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _same_url(left: str, right: str) -> bool:
    return left.rstrip("/") == right.rstrip("/")


def _origin(url: str) -> tuple[str, str]:
    parsed = urlsplit(url)
    return parsed.scheme.casefold(), parsed.netloc.casefold()
