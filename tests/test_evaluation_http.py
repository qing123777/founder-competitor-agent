from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from pricing_agent.evaluation import GoldenCase
from pricing_agent.evaluation_http import (
    EvaluationRunError,
    HttpPredictionAdapter,
    HttpRunAPI,
)


def _case(case_id: str = "fernly-pro") -> GoldenCase:
    return GoldenCase(
        id=case_id,
        expected_label="verified",
        page_kind="real_saved_page",
        confirmed_by="team-member",
        product_description="AI support agent for SaaS",
        competitor_name="Fernly",
        pricing_url="https://fernly.example/pricing",
        target_company="Fernly",
        target_plan="Pro",
        target_kind="price",
        target_billing="monthly",
    )


@contextmanager
def _api(
    *, rate_limited: bool = False, duplicate_claim: bool = False
) -> Iterator[tuple[HttpRunAPI, dict[str, int]]]:
    state = {"posts": 0, "gets": 0}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def _reply(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:  # noqa: N802
            assert self.path == "/api/runs"
            state["posts"] += 1
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length))
            if rate_limited:
                self._reply(429, {"detail": "3 runs per 24 hours"})
                return
            assert body["competitor_url"] == "https://fernly.example/pricing"
            self._reply(201, {"id": "run-1"})

        def do_GET(self) -> None:  # noqa: N802
            state["gets"] += 1
            if self.path == "/api/runs/run-1/review":
                self._reply(
                    200,
                    {
                        "unit_prices": [
                            {
                                "unit": "seat",
                                "prices": [{"company": "Fernly", "plan": "Pro", "low": "49", "high": "49"}],
                            }
                        ]
                    },
                )
                return
            assert self.path == "/api/runs/run-1"
            status = "running" if state["gets"] == 1 else "done"
            self._reply(
                200,
                {
                    "status": status,
                    "pending_question": None,
                    "claims": []
                    if status == "running"
                    else [
                        {
                            "company": "Fernly",
                            "plan": "Pro",
                            "kind": "price",
                            "billing": "monthly",
                            "inclusion": None,
                            "value_text": "$49/month",
                            "label": "verified",
                            "support_check": {
                                "quote_found": True,
                                "numbers_match": True,
                                "nli_score": 0.96,
                            },
                            "source": {"url": "https://fernly.example/pricing"},
                        },
                        *(
                            [
                                {
                                    "company": "Fernly",
                                    "plan": "Pro",
                                    "kind": "price",
                                    "billing": "monthly",
                                    "inclusion": None,
                                    "value_text": "$588/year",
                                    "label": "verified",
                                    "source": {"url": "https://fernly.example/pricing"},
                                }
                            ]
                            if duplicate_claim
                            else []
                        ),
                    ],
                },
            )

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield HttpRunAPI(f"http://127.0.0.1:{server.server_port}"), state
    finally:
        server.shutdown()


def test_deployed_adapter_polls_public_run_and_maps_claim_and_review() -> None:
    with _api() as (api, state):
        [prediction] = HttpPredictionAdapter(api, poll_seconds=0).run([_case()])

    assert state == {"posts": 1, "gets": 3}
    assert prediction.predicted_label == "verified"
    assert prediction.retrieved_source_ids == ("https://fernly.example/pricing",)
    assert prediction.cited_source_ids == ("https://fernly.example/pricing",)
    assert prediction.reported_price_ids == ("$49/month",)
    assert prediction.evaluator_rejected is False
    assert prediction.unit_prices == {
        "Fernly|Pro|seat|low": 49,
        "Fernly|Pro|seat|high": 49,
    }


def test_deployed_adapter_can_select_the_correct_billing_period() -> None:
    case = _case()
    monthly = {
        "company": "Fernly",
        "plan": "Pro",
        "kind": "price",
        "billing": "monthly",
        "inclusion": None,
    }
    annual = {**monthly, "billing": "annual"}

    from pricing_agent.evaluation_http import _matches

    assert _matches(case, monthly)
    assert not _matches(case, annual)


def test_deployed_adapter_refuses_oversized_batch_before_using_demo_quota() -> None:
    with _api() as (api, state):
        adapter = HttpPredictionAdapter(api, max_runs=3)
        with pytest.raises(EvaluationRunError, match="no runs were sent.*dedicated evaluation deployment"):
            adapter.run([_case(str(index)) for index in range(4)])

    assert state["posts"] == 0


def test_deployed_adapter_explains_the_public_demo_rate_limit() -> None:
    with _api(rate_limited=True) as (api, state):
        with pytest.raises(EvaluationRunError, match="three runs per visitor per day"):
            HttpPredictionAdapter(api).run([_case()])

    assert state["posts"] == 1


def test_known_public_demo_cannot_be_configured_above_its_limit() -> None:
    api = HttpRunAPI("https://pricing-app-4moo.onrender.com")

    with pytest.raises(ValueError, match="cannot be configured above three"):
        HttpPredictionAdapter(api, max_runs=4)


def test_deployed_adapter_saves_raw_completed_run_before_translation_error(tmp_path) -> None:
    with _api(duplicate_claim=True) as (api, _state):
        adapter = HttpPredictionAdapter(api, poll_seconds=0, artifact_dir=tmp_path)
        with pytest.raises(EvaluationRunError, match="target matched 2 claims"):
            adapter.run([_case()])

    artifact = tmp_path / "001-fernly-pro.json"
    saved = json.loads(artifact.read_text(encoding="utf-8"))
    assert saved["case_id"] == "fernly-pro"
    assert saved["run_id"] == "run-1"
    assert len(saved["run"]["claims"]) == 2
    assert saved["review"]["unit_prices"][0]["unit"] == "seat"


def test_deployed_adapter_refuses_existing_artifacts_before_starting(tmp_path) -> None:
    (tmp_path / "001-fernly-pro.json").write_text("{}", encoding="utf-8")
    with _api() as (api, state):
        with pytest.raises(EvaluationRunError, match="artifacts already exist"):
            HttpPredictionAdapter(api, poll_seconds=0, artifact_dir=tmp_path).run([_case()])

    assert state["posts"] == 0
