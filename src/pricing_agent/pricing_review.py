"""Validate the draft pricing queue and prepare metadata-only human review materials."""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DraftCase:
    id: str
    product_description: str
    company_id: str
    company_name: str
    pricing_url_hint: str | None
    pricing_unit_hint: str | None
    evaluation_focus: tuple[str, ...]
    notes: str


def load_draft_cases(path: Path) -> list[DraftCase]:
    """Load the unconfirmed queue, rejecting duplicate or accidentally answered rows."""
    rows: list[DraftCase] = []
    seen_ids: set[str] = set()
    seen_companies: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: invalid JSON") from exc
        if not isinstance(raw, dict):
            raise ValueError(f"{path}:{line_number}: case must be an object")
        case_id = _text(raw, "id", path, line_number)
        if case_id in seen_ids:
            raise ValueError(f"{path}:{line_number}: duplicate case id {case_id!r}")
        target = raw.get("target_company")
        if not isinstance(target, dict):
            raise ValueError(f"{path}:{line_number}: target_company must be an object")
        company_id = _text(target, "id", path, line_number)
        if company_id in seen_companies:
            raise ValueError(f"{path}:{line_number}: duplicate target company id {company_id!r}")
        if raw.get("review_status") != "unconfirmed":
            raise ValueError(f"{path}:{line_number}: draft review_status must remain unconfirmed")
        for field in (
            "deployed_run_id",
            "reviewer",
            "reviewed_at",
            "confirmed_competitors",
            "confirmed_claims",
        ):
            if raw.get(field) is not None:
                raise ValueError(f"{path}:{line_number}: draft field {field} must remain null")
        focuses = raw.get("evaluation_focus")
        if not isinstance(focuses, list) or not focuses or not all(isinstance(item, str) for item in focuses):
            raise ValueError(f"{path}:{line_number}: evaluation_focus must be a non-empty string list")
        rows.append(
            DraftCase(
                id=case_id,
                product_description=_text(raw, "product_description", path, line_number),
                company_id=company_id,
                company_name=_text(target, "name", path, line_number),
                pricing_url_hint=_optional_text(target.get("pricing_url_hint")),
                pricing_unit_hint=_optional_text(target.get("pricing_unit_hint")),
                evaluation_focus=tuple(focuses),
                notes=str(raw.get("notes") or ""),
            )
        )
        seen_ids.add(case_id)
        seen_companies.add(company_id)
    if not rows:
        raise ValueError(f"{path}: no cases")
    return rows


def manifest_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_url(url: str, *, timeout_seconds: float = 20) -> dict[str, object]:
    """Check status and redirects without retaining a response body."""
    headers = {"User-Agent": "founder-competitor-agent-url-audit/1.0"}
    request = urllib.request.Request(url, method="HEAD", headers=headers)
    try:
        return _open_metadata(request, timeout_seconds)
    except urllib.error.HTTPError as error:
        if error.code not in {400, 403, 405}:
            return _http_error(url, error)
    except (urllib.error.URLError, TimeoutError) as error:
        return _network_error(url, error)
    # Some pricing sites reject HEAD. A one-byte GET distinguishes that from an absent page; its body is
    # closed immediately and never stored.
    request = urllib.request.Request(url, headers={**headers, "Range": "bytes=0-0"})
    try:
        return _open_metadata(request, timeout_seconds)
    except urllib.error.HTTPError as error:
        return _http_error(url, error)
    except (urllib.error.URLError, TimeoutError) as error:
        return _network_error(url, error)


def audit_cases(
    cases: Sequence[DraftCase],
    *,
    checker: Callable[[str], dict[str, object]] = check_url,
    workers: int = 6,
) -> list[dict[str, object]]:
    """Return one ordered metadata record per draft case."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            case.id: pool.submit(checker, case.pricing_url_hint)
            for case in cases
            if case.pricing_url_hint is not None
        }
        results = []
        for case in cases:
            checked = (
                futures[case.id].result()
                if case.pricing_url_hint is not None
                else {
                    "requested_url": None,
                    "final_url": None,
                    "status_code": None,
                    "state": "discovery_required",
                    "error": None,
                }
            )
            results.append({"case_id": case.id, "company": case.company_name, **checked})
        return results


def audit_document(manifest: Path, cases: Sequence[DraftCase], results: Sequence[dict[str, object]]) -> dict:
    states: dict[str, int] = {}
    for result in results:
        state = str(result["state"])
        states[state] = states.get(state, 0) + 1
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "manifest": manifest.as_posix(),
        "manifest_sha256": manifest_sha256(manifest),
        "case_count": len(cases),
        "state_counts": dict(sorted(states.items())),
        "body_content_saved": False,
        "results": list(results),
    }


def review_packet(cases: Sequence[DraftCase], results: Sequence[dict[str, object]]) -> str:
    """Create an exception-first checklist with a small coverage pilot."""
    by_id = {str(result["case_id"]): result for result in results}
    pilot_ids = {
        "real-tidio-support-conversations",
        "real-chatfuel-agency-credits",
        "real-parloa-voice-chat-mixed",
        "real-callin-agency-minutes",
        "real-zendesk-seat-resolution",
        "real-rasa-enterprise-platform",
    }
    ordered = sorted(
        cases,
        key=lambda case: (
            0 if case.id in pilot_ids else 1,
            _review_priority(case, by_id[case.id]),
            case.id,
        ),
    )
    lines = [
        "# Pricing golden-set review packet",
        "",
        "Generated from the unconfirmed manifest. URL status is routing metadata, never ground truth.",
        "Start with the six-case coverage pilot. Defer the remaining cases unless the pilot exposes a gap.",
        "Safe defaults: inaccessible or ambiguous evidence = cannot verify; missing public price = no "
        "numeric",
        "price; mixed units stay separate. A case passes only when every material citation opens and its "
        "math",
        "checks out. Automation never marks a claim human-confirmed.",
        "",
    ]
    for index in range(0, len(ordered), 3):
        lines.extend(
            (
                f"## Wave {index // 3 + 1}",
                "",
                "At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;",
                "write notes only for failures, ambiguity, or corrections.",
                "",
            )
        )
        for case in ordered[index : index + 3]:
            audit = by_id[case.id]
            final = audit.get("final_url") or "discover in the app"
            priority = _review_priority(case, audit)
            queue = "**coverage pilot**" if case.id in pilot_ids else "deferred"
            lines.extend(
                (
                    f"### {case.company_name} — `{case.id}`",
                    "",
                    f"- Queue: {queue}; priority {priority}",
                    f"- Product description: {case.product_description}",
                    f"- Pricing route: {final}",
                    f"- URL audit: {audit['state']}"
                    + (f" (HTTP {audit['status_code']})" if audit.get("status_code") is not None else ""),
                    f"- Unit hint (unverified): {case.pricing_unit_hint or 'none'}",
                    f"- Review focus: {', '.join(case.evaluation_focus)}",
                    "- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify",
                    "- [ ] Material citations open and support their claims; unit math is correct and units "
                    "stay separate.",
                    "- Run ID / reviewer / date: `[TEAM INPUT]`",
                    "- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`",
                    "",
                )
            )
    return "\n".join(lines)


def _review_priority(case: DraftCase, audit: dict[str, object]) -> int:
    if audit.get("state") not in {"reachable", "redirected"}:
        return 0
    risky = {"mixed_units", "contact_sales_check", "unknown_handling", "no_made_up_price"}
    return 1 if risky.intersection(case.evaluation_focus) else 2


def _text(raw: dict[str, Any], field: str, path: Path, line_number: int) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path}:{line_number}: {field} must be non-empty text")
    return value.strip()


def _optional_text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _open_metadata(request: urllib.request.Request, timeout: float) -> dict[str, object]:
    with urllib.request.urlopen(request, timeout=timeout) as response:
        status = int(response.status)
        final = response.geturl()
    return {
        "requested_url": request.full_url,
        "final_url": final,
        "status_code": status,
        "state": "redirected" if final.rstrip("/") != request.full_url.rstrip("/") else "reachable",
        "error": None,
    }


def _http_error(url: str, error: urllib.error.HTTPError) -> dict[str, object]:
    return {
        "requested_url": url,
        "final_url": error.geturl(),
        "status_code": error.code,
        "state": "access_blocked" if error.code in {401, 403, 429} else "http_error",
        "error": f"HTTP {error.code}: {error.reason}",
    }


def _network_error(url: str, error: BaseException) -> dict[str, object]:
    return {
        "requested_url": url,
        "final_url": None,
        "status_code": None,
        "state": "network_error",
        "error": f"{type(error).__name__}: {error}",
    }
