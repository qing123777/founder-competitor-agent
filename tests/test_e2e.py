"""End-to-end: the founder's whole journey in a real browser. Extend this test as the core flow grows."""

from __future__ import annotations

import re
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
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    Pages,
    _free_port,
    follow_up_model,
    pricing_page_and_model,
)

ROOT = Path(__file__).resolve().parents[1]
WEB_DIST = ROOT / "web" / "dist"
KNOWLEDGE_SEED = ROOT / "data" / "knowledge_base" / "seed.json"


@pytest.fixture
def live_app(settings: Settings) -> Iterator[str]:
    if not (WEB_DIST / "index.html").exists():
        pytest.fail("Build the frontend first (npm run build in web/); the check command does this.")
    port = _free_port()
    app = create_app(replace(settings, web_dist=WEB_DIST, knowledge_seed=KNOWLEDGE_SEED))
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
    live_app: str, page: Page, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    # The support check waits until the test lets it go, so the run is caught mid-way.
    release = threading.Event()
    fake_nli.before_answer = lambda: None if release.wait(60) else None

    page.goto(live_app)
    page.get_by_label("Your product and customers").fill("An AI support agent for SaaS companies")
    page.get_by_label("Competitor pricing page").fill(PRICING_URL)
    page.get_by_role("button", name="Start run").click()

    # Live progress streams in while the run goes on, and a reload mid-run shows where it is.
    progress = page.get_by_role("region", name="Live progress")
    claim = progress.get_by_role("listitem").filter(has_text="Checking the quote on the saved page…")
    expect(claim).to_be_visible(timeout=30_000)
    expect(claim.get_by_text("Evaluator agent")).to_be_visible()
    page.reload()
    expect(claim).to_be_visible(timeout=10_000)
    claim.get_by_role("button").click()
    details = progress.get_by_role("region", name=re.compile("^Details of"))
    expect(details.get_by_text("Found a price: $49 per seat / month")).to_be_visible()
    expect(details.get_by_text("→ Handed to the evaluator agent")).to_be_visible()

    release.set()
    expect(progress.get_by_role("listitem").filter(has_text="Verified").first).to_be_visible(timeout=30_000)

    matrix = page.get_by_role("region", name="Evidence matrix")
    expect(matrix).to_be_visible(timeout=30_000)
    expect(matrix.get_by_role("columnheader", name="Fernly")).to_be_visible()
    cell = matrix.get_by_role("cell", name="$49 per seat / month")
    expect(cell.get_by_text("verified")).to_be_visible()
    expect(cell.get_by_role("button", name="Citation 1")).to_be_visible()

    # The citation opens a side panel: our saved page with the quote highlighted, a live link to the quote,
    # the source details and what the evaluator agent did.
    cell.get_by_role("button", name="Citation 1").click()
    panel = page.get_by_role("dialog", name="Citation 1")
    expect(panel.locator("mark")).to_have_text(PRICING_QUOTE)
    expect(panel.get_by_role("link", name="Open the live page at the quote")).to_have_attribute(
        "href", re.compile(r"^https://fernly\.example/pricing#:~:text=%2449%20per%20seat")
    )
    expect(panel.get_by_text("official")).to_be_visible()
    expect(panel.get_by_text("Quote on the saved page: yes")).to_be_visible()
    expect(panel.get_by_text("NLI support score: 0.97")).to_be_visible()

    panel.get_by_role("button", name="Close").click()
    expect(panel).to_be_hidden()
    expect(matrix).to_be_visible()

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


def test_founder_searches_the_company_directory_and_sees_each_fact_s_source(
    live_app: str, page: Page
) -> None:
    page.goto(live_app)
    page.get_by_role("link", name="Company directory").click()

    directory = page.get_by_role("region", name="Company directory")
    page.get_by_label("Search companies").fill("voice")
    directory.get_by_role("button", name="small businesses").click()

    newo = directory.get_by_role("article", name="Newo")
    expect(newo).to_be_visible()
    expect(directory.get_by_role("article", name="Tidio")).to_have_count(0)
    fact = newo.get_by_role("listitem").filter(has_text="Pricing page")
    expect(fact.get_by_role("link", name="newo.ai").first).to_be_visible()
    expect(fact).to_contain_text("read 20")
