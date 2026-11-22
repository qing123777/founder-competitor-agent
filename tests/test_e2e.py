"""End-to-end: the founder's whole journey in a real browser. Extend this test as the core flow grows."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
import uvicorn
from playwright.sync_api import Page, expect

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    Pages,
    _free_port,
    follow_up_model,
    pricing_page_and_model,
)

WEB_DIST = Path(__file__).resolve().parents[1] / "web" / "dist"


@pytest.fixture
def live_app(settings: Settings) -> Iterator[str]:
    if not (WEB_DIST / "index.html").exists():
        pytest.fail("Build the frontend first (npm run build in web/); the check command does this.")
    port = _free_port()
    app = create_app(replace(settings, web_dist=WEB_DIST))
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            httpx.get(base, timeout=1)
            break
        except httpx.HTTPError:
            time.sleep(0.1)
    yield base
    server.should_exit = True
    thread.join(timeout=10)


def test_founder_starts_a_run_and_sees_a_checked_and_verified_price_in_the_evidence_matrix(
    live_app: str, page: Page, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)

    page.goto(live_app)
    page.get_by_label("Your product and customers").fill("An AI support agent for SaaS companies")
    page.get_by_label("Competitor pricing page").fill(PRICING_URL)
    page.get_by_role("button", name="Start run").click()

    matrix = page.get_by_role("region", name="Evidence matrix")
    expect(matrix).to_be_visible(timeout=30_000)
    expect(matrix.get_by_role("columnheader", name="Fernly")).to_be_visible()
    cell = matrix.get_by_role("cell", name="$49 per seat / month")
    expect(cell.get_by_text("verified")).to_be_visible()
    expect(cell.get_by_role("button", name="Citation 1")).to_be_visible()

    # The evaluator agent checked the claim; what it did is shown with the claim.
    cell.get_by_text("What the evaluator agent did").click()
    expect(cell.get_by_text("Quote on the saved page: yes")).to_be_visible()
    expect(cell.get_by_text("NLI support score: 0.97")).to_be_visible()

    # Follow-ups are answered from the evidence; a price for the founder's product is never named.
    fake_llm.script = follow_up_model(
        "answer_from_evidence", {"answer": "Fernly charges per seat on its Pro plan.", "citations": [1]}
    )
    followups = page.get_by_role("region", name="Follow-up questions")
    followups.get_by_label("Ask about the evidence").fill("How does Fernly charge?")
    followups.get_by_role("button", name="Ask").click()
    expect(followups.get_by_text("Fernly charges per seat on its Pro plan.")).to_be_visible(timeout=60_000)
    followups.get_by_label("Ask about the evidence").fill("What should I charge?")
    followups.get_by_role("button", name="Ask").click()
    expect(followups.get_by_text("I don't suggest a price for your product", exact=False)).to_be_visible()

    # The run ends at the human checkpoint.
    checkpoint = page.get_by_role("region", name="Human checkpoint")
    expect(checkpoint.get_by_text("The run ends here", exact=False)).to_be_visible()
    checkpoint.get_by_label("Your decision (optional)").fill("Price per resolved ticket, not per seat.")
    checkpoint.get_by_role("button", name="Save my decision").click()
    expect(checkpoint.get_by_text("The run has ended", exact=False)).to_be_visible()
    expect(checkpoint.get_by_text("Price per resolved ticket, not per seat.")).to_be_visible()
