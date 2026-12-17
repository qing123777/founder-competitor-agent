"""Black-box golden-set runs through the app's public HTTP API.

The adapter deliberately uses only the same endpoints as the browser.  It has no limit bypass and never
answers a direction question on the founder's behalf.  A public demo batch is capped before the first run,
so an oversized evaluation cannot consume some quota and then fail halfway through.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener

from pricing_agent.evaluation import GoldenCase, Prediction

PUBLIC_DEMO_HOST = "pricing-app-4moo.onrender.com"
PUBLIC_DEMO_RUN_LIMIT = 3
RUNNING = {"proposing", "running"}
TERMINAL = {"done", "failed"}


class EvaluationRunError(RuntimeError):
    """A case could not complete through the public workflow."""


class HttpRunAPI:
    """Small cookie-preserving client for the browser-facing run endpoints."""

    def __init__(self, base_url: str, *, timeout_seconds: float = 30) -> None:
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base_url must be an http(s) URL")
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout_seconds = timeout_seconds
        self._opener = build_opener(HTTPCookieProcessor(CookieJar()))

    def request(self, method: str, path: str, body: Mapping[str, object] | None = None) -> dict[str, Any]:
        data = json.dumps(body).encode() if body is not None else None
        request = Request(
            urljoin(self.base_url, path.lstrip("/")),
            data=data,
            method=method,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                decoded = json.loads(response.read())
        except HTTPError as exc:
            detail = _error_detail(exc.read())
            if exc.code == 429:
                raise EvaluationRunError(
                    f"The app refused another run (HTTP 429): {detail}. "
                    "The public demo allows only three runs per visitor per day; use a dedicated evaluation "
                    "deployment or wait for its quota to reset."
                ) from exc
            raise EvaluationRunError(f"{method} {path} failed (HTTP {exc.code}): {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise EvaluationRunError(f"Could not reach {self.base_url}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise EvaluationRunError(f"{method} {path} returned invalid JSON") from exc
        if not isinstance(decoded, dict):
            raise EvaluationRunError(f"{method} {path} returned a non-object JSON response")
        return decoded


@dataclass
class HttpPredictionAdapter:
    """Run confirmed cases against a deployed app and translate its public output into predictions."""

    api: HttpRunAPI
    max_runs: int = PUBLIC_DEMO_RUN_LIMIT
    poll_seconds: float = 1.0
    case_timeout_seconds: float = 900
    artifact_dir: Path | None = None

    def __post_init__(self) -> None:
        if self.max_runs < 1:
            raise ValueError("max_runs must be positive")
        if self.poll_seconds < 0 or self.case_timeout_seconds <= 0:
            raise ValueError("poll_seconds must be non-negative and case_timeout_seconds must be positive")
        if urlsplit(self.api.base_url).hostname == PUBLIC_DEMO_HOST and self.max_runs > PUBLIC_DEMO_RUN_LIMIT:
            raise ValueError("The public demo cap cannot be configured above three runs per day")

    def run(self, cases: Sequence[GoldenCase]) -> Sequence[Prediction]:
        if len(cases) > self.max_runs:
            raise EvaluationRunError(
                f"Refusing to start {len(cases)} cases with max_runs={self.max_runs}; no runs were sent. "
                "Use at most three cases on the public demo. A 20-30 case baseline needs a dedicated "
                "evaluation deployment with its own limit configuration."
            )
        artifact_paths = [self._artifact_path(index, case) for index, case in enumerate(cases, start=1)]
        existing = [path for path in artifact_paths if path is not None and path.exists()]
        if existing:
            raise EvaluationRunError(
                "Refusing to start because completed-run artifacts already exist: "
                + ", ".join(str(path) for path in existing)
            )
        return [
            self._run_case(case, artifact_path)
            for case, artifact_path in zip(cases, artifact_paths, strict=True)
        ]

    def _run_case(self, case: GoldenCase, artifact_path: Path | None = None) -> Prediction:
        description, pricing_url = _run_inputs(case)
        started = self.api.request(
            "POST",
            "/api/runs",
            {"product_description": description, "competitor_url": pricing_url},
        )
        run_id = str(started.get("id") or "")
        if not run_id:
            raise EvaluationRunError(f"case {case.id}: the app did not return a run id")
        deadline = time.monotonic() + self.case_timeout_seconds
        while True:
            run = self.api.request("GET", f"/api/runs/{run_id}")
            if run.get("pending_question"):
                raise EvaluationRunError(
                    f"case {case.id}: the agent asked a direction question; the evaluation will not answer "
                    "on the founder's behalf"
                )
            status = str(run.get("status") or "")
            if status in TERMINAL:
                break
            if status not in RUNNING:
                raise EvaluationRunError(f"case {case.id}: unexpected run status {status!r}")
            if time.monotonic() >= deadline:
                raise EvaluationRunError(
                    f"case {case.id}: run {run_id} did not finish within {self.case_timeout_seconds:g}s"
                )
            time.sleep(self.poll_seconds)
        review = self.api.request("GET", f"/api/runs/{run_id}/review")
        if artifact_path is not None:
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_text(
                json.dumps(
                    {"case_id": case.id, "run_id": run_id, "run": run, "review": review},
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
        return prediction_from_run(case, run, review)

    def _artifact_path(self, index: int, case: GoldenCase) -> Path | None:
        if self.artifact_dir is None:
            return None
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", case.id).strip(".-") or "case"
        return self.artifact_dir / f"{index:03d}-{slug}.json"


def prediction_from_run(
    case: GoldenCase, run: Mapping[str, object], review: Mapping[str, object] | None = None
) -> Prediction:
    """Translate one completed public run into the claim-level golden-set contract."""
    raw_claims = run.get("claims")
    claims = (
        [claim for claim in raw_claims if isinstance(claim, dict)] if isinstance(raw_claims, list) else []
    )
    source_urls: list[str] = []
    for claim in claims:
        raw_source = claim.get("source")
        if isinstance(raw_source, dict) and raw_source.get("url"):
            source_urls.append(str(raw_source["url"]))
    retrieved = tuple(dict.fromkeys(source_urls))
    matches = [claim for claim in claims if _matches(case, claim)]
    if not matches:
        return Prediction(id=case.id, predicted_label="unknown", retrieved_source_ids=retrieved)
    if len(matches) > 1:
        raise EvaluationRunError(
            f"case {case.id}: target matched {len(matches)} claims; add target_source_url or a more specific "
            "company/plan/kind/inclusion selector"
        )
    claim = matches[0]
    raw_source = claim.get("source")
    source: Mapping[str, object] = raw_source if isinstance(raw_source, dict) else {}
    source_url = str(source.get("url") or "")
    label = str(claim.get("label") or "unknown")
    if label not in {"verified", "company-claimed", "outdated", "conflicting", "unknown"}:
        raise EvaluationRunError(f"case {case.id}: claim returned unknown label {label!r}")
    prices = ()
    if claim.get("kind") == "price" and claim.get("value_text"):
        prices = (str(claim["value_text"]),)
    return Prediction(
        id=case.id,
        predicted_label=label,
        retrieved_source_ids=retrieved,
        cited_source_ids=(source_url,) if source_url else (),
        evaluator_rejected=_rejected(claim.get("support_check")),
        reported_price_ids=prices,
        unit_prices=_unit_prices(review or {}),
    )


def prediction_dict(prediction: Prediction) -> dict[str, object]:
    """JSON-ready representation written by the deployed evaluation runner."""
    return {
        "id": prediction.id,
        "predicted_label": prediction.predicted_label,
        "retrieved_source_ids": list(prediction.retrieved_source_ids),
        "cited_source_ids": list(prediction.cited_source_ids),
        "evaluator_rejected": prediction.evaluator_rejected,
        "reported_price_ids": list(prediction.reported_price_ids),
        "unit_prices": {key: str(value) for key, value in prediction.unit_prices.items()},
    }


def _run_inputs(case: GoldenCase) -> tuple[str, str]:
    missing = [
        name
        for name, value in (
            ("product_description", case.product_description),
            ("pricing_url", case.pricing_url),
            ("target_kind", case.target_kind),
        )
        if not value
    ]
    if missing:
        raise EvaluationRunError(f"case {case.id}: deployed evaluation needs {', '.join(missing)}")
    return str(case.product_description), str(case.pricing_url)


def _matches(case: GoldenCase, claim: Mapping[str, object]) -> bool:
    expected = {
        "company": case.target_company,
        "plan": case.target_plan,
        "kind": case.target_kind,
        "billing": case.target_billing,
        "inclusion": case.target_inclusion,
    }
    if any(value is not None and str(claim.get(field) or "") != value for field, value in expected.items()):
        return False
    if case.target_source_url is not None:
        source = claim.get("source")
        return isinstance(source, dict) and source.get("url") == case.target_source_url
    return True


def _rejected(check: object) -> bool:
    if not isinstance(check, dict):
        return False
    if check.get("quote_found") is False or check.get("numbers_match") is False:
        return True
    score = check.get("nli_score")
    return isinstance(score, int | float) and score < 0.8


def _unit_prices(review: Mapping[str, object]) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    groups = review.get("unit_prices")
    if not isinstance(groups, list):
        return out
    for group in groups:
        if not isinstance(group, dict):
            continue
        unit = str(group.get("unit") or "")
        for price in group.get("prices", []):
            if not isinstance(price, dict):
                continue
            stem = "|".join((str(price.get("company") or ""), str(price.get("plan") or ""), unit))
            for bound in ("low", "high"):
                value = price.get(bound)
                if value is None:
                    continue
                try:
                    out[f"{stem}|{bound}"] = Decimal(str(value))
                except InvalidOperation:
                    continue
    return out


def _error_detail(body: bytes) -> str:
    try:
        decoded = json.loads(body)
    except json.JSONDecodeError:
        return body.decode(errors="replace") or "no detail"
    if isinstance(decoded, dict) and decoded.get("detail"):
        return str(decoded["detail"])
    return str(decoded)
