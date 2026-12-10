"""End-to-end: the founder's whole journey in a real browser. Extend this test as the core flow grows."""

from __future__ import annotations

import re
import threading
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from pricing_agent.app import create_app
from pricing_agent.settings import Settings
from tests.conftest import (
    FAQ_URL,
    KNOWLEDGE_SEED,
    PRICING_HTML,
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    FakeWeb,
    Pages,
    follow_up_model,
    main_and_evaluator,
    serve,
    tavily_answers,
    tool_steps,
    tool_turns,
    with_fake_tavily,
)

ROOT = Path(__file__).resolve().parents[1]
WEB_DIST = ROOT / "web" / "dist"
FEATURE = "Slack handoff to a human agent"
# Two official pages with no date disagree on what Pro includes, so the founder gets one review card.
USAGE_QUOTE = "2,000 conversations / month included"
FAQ_USAGE_QUOTE = "The Pro plan includes 2,500 conversations / month."


@pytest.fixture
def live_app(settings: Settings, fake_web: FakeWeb) -> Iterator[str]:
    """The app on a real port, with the real knowledge base seed and a fake Tavily on `fake_web`."""
    if not (WEB_DIST / "index.html").exists():
        pytest.fail("Build the frontend first (npm run build in web/); the check command does this.")
    searching = with_fake_tavily(settings, fake_web)
    with serve(create_app(replace(searching, web_dist=WEB_DIST, knowledge_seed=KNOWLEDGE_SEED))) as base:
        yield base


def test_founder_starts_a_run_and_sees_a_checked_and_verified_price_in_the_evidence_matrix(
    live_app: str, page: Page, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages, fake_web: FakeWeb
) -> None:
    # The main agent records the Pro price and one key feature of the plan (ticket #7).
    pages.add(
        PRICING_URL,
        PRICING_HTML.replace("</div>", f"<ul><li>{FEATURE}</li><li>{USAGE_QUOTE}</li></ul></div>"),
    )
    pages.add(FAQ_URL, f"<html><body><p>{FAQ_USAGE_QUOTE}</p></body></html>")
    feature = {"company": "Fernly", "plan": "Pro", "kind": "included", "inclusion": "feature"}
    usage = {
        "company": "Fernly",
        "plan": "Pro",
        "kind": "included",
        "inclusion": "usage",
        "unit": "conversation",
    }
    fake_llm.script = main_and_evaluator(
        tool_steps(
            (
                "record_claim",
                {
                    "company": "Fernly",
                    "plan": "Pro",
                    "kind": "price",
                    "value_text": "$49 per seat / month",
                    "quote": PRICING_QUOTE,
                },
            ),
            ("record_claim", {**feature, "value_text": FEATURE, "quote": FEATURE}),
            ("record_claim", {**usage, "value_text": "2,000 conversations / month", "quote": USAGE_QUOTE}),
            ("read_page", {"url": FAQ_URL}),
            (
                "record_claim",
                {
                    **usage,
                    "value_text": "2,500 conversations / month",
                    "quote": FAQ_USAGE_QUOTE,
                    "source_url": FAQ_URL,
                },
            ),
        )
    )
    # The main agent reads the knowledge base and searches the web, then proposes Fernly, found by search.
    hit = {"title": "Fernly: AI support agent", "url": "https://fernly.example/", "content": "Support"}
    tavily_answers(fake_web, [hit])
    fernly = {
        "name": "Fernly",
        "website": "https://fernly.example/",
        "pricing_url": PRICING_URL,
        "what_it_does": "AI support agent for SaaS",
        "tags": ["does:customer support", "pricing_unit:seat"],
    }
    fake_llm.script = main_and_evaluator(
        fake_llm.script,
        proposal=tool_turns(
            [("search_knowledge_base", {"query": "support"}), ("search_web", {"query": "AI support agent"})],
            [("propose_competitors", {"product_tags": ["does:customer support"], "competitors": [fernly]})],
        ),
    )
    # The support check waits until the test lets it go, so the run is caught mid-way.
    release = threading.Event()

    def entailment(premise: str, hypothesis: str) -> float:
        if FEATURE not in premise:  # only the feature's check goes through; the others wait
            release.wait(60)
        return 0.97

    fake_nli.entailment = entailment

    page.goto(live_app)
    page.get_by_label("Your product and customers").fill("An AI support agent for SaaS companies")
    page.get_by_role("button", name="Find competitors").click()

    # Before any price search, the founder confirms the proposed competitors: here Fernly only.
    proposal = page.get_by_role("region", name="Competitor proposal")
    expect(proposal).to_be_visible(timeout=60_000)
    chip = proposal.get_by_role("listitem", name="Fernly")
    expect(chip.get_by_text("Web search only")).to_be_visible()
    expect(chip.get_by_text("customer support (shared with you)")).to_be_visible()
    # The other two come from the company directory and share the founder's customer-support tag; which ones
    # depends on the seed, so remove both whatever their names.
    expect(proposal.get_by_role("listitem")).to_have_count(3)
    expect(
        proposal.get_by_role("listitem").filter(has_text="customer support (shared with you)")
    ).to_have_count(3)
    removes = proposal.get_by_role("button", name=re.compile("^Remove "))
    labels = [str(b.get_attribute("aria-label")) for b in removes.all()]
    for label in labels:
        if label != "Remove Fernly":
            proposal.get_by_role("button", name=label, exact=True).click()
    expect(proposal.get_by_role("listitem")).to_have_count(1)
    proposal.get_by_role("button", name="Confirm competitors").click()

    # Live progress streams in while the run goes on (#41), and a reload mid-run shows where it is.
    progress = page.get_by_role("region", name="Live progress")
    # The feature's check goes through: its slip lands in the stage's small evidence table.
    landed = progress.get_by_role(
        "button", name=f"Fernly Pro, key features: {FEATURE}. verified. Open its source"
    )
    expect(landed).to_be_visible(timeout=30_000)
    # The price is still on the evaluator agent's desk, and Fernly's step card says it is being checked.
    price = progress.get_by_role(
        "button", name="Fernly Pro, plan price: $49 per seat / month. being checked. Open its source"
    )
    expect(price).to_be_visible(timeout=30_000)
    card = progress.get_by_role("list", name="Competitors").get_by_role("listitem").filter(has_text="Fernly")
    expect(card.get_by_text("Checking facts")).to_be_visible()
    # The now-line says what the evaluator agent does.
    expect(
        progress.get_by_text(re.compile(r"^Checking .+ against (the|their) saved pages?$"))
    ).to_be_visible()
    page.reload()
    expect(price).to_be_visible(timeout=10_000)
    expect(landed).to_be_visible()
    price.click()  # a slip opens its source in the citation panel
    source = page.get_by_role("dialog", name="Citation 1")
    expect(source.locator("mark")).to_have_text(PRICING_QUOTE)
    source.get_by_role("button", name="Close").click()
    expect(source).to_be_hidden()

    release.set()
    # When the run ends, the stage folds to one line. Basic keeps the summary short; Advanced opens the
    # complete matrix where every checked fact can be read.
    expect(progress.get_by_text(re.compile(r"^Finished in \d+:\d\d$"))).to_be_visible(timeout=30_000)
    expect(progress.get_by_role("table")).to_have_count(0)

    expect(page.get_by_role("button", name="Basic")).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("region", name="Evidence matrix")).to_have_count(0)
    page.get_by_role("button", name="Advanced").click()
    matrix = page.get_by_role("region", name="Evidence matrix")
    expect(matrix).to_be_visible(timeout=30_000)
    expect(matrix.get_by_role("columnheader", name="Fernly")).to_be_visible()
    cell = matrix.get_by_role("cell", name="$49 per seat / month")
    expect(cell.get_by_text("verified")).to_be_visible()
    expect(cell.get_by_role("button", name="Citation 1")).to_be_visible()
    expect(matrix.get_by_role("columnheader")).to_have_count(1)  # only the confirmed competitor
    # What the plan includes is its own checked claim, in its own row.
    features = matrix.get_by_role("row", name=re.compile("^Key features"))
    expect(features.get_by_text(FEATURE)).to_be_visible()
    expect(features.get_by_text("verified")).to_be_visible()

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
    answers = followups.get_by_role("list")  # a screen reader's status line repeats each answer once
    followups.get_by_label("Ask about the evidence").fill("How does Fernly charge?")
    followups.get_by_role("button", name="Ask").click()
    # Checked in full on the server, then typed out, then tagged as checked (#42).
    expect(answers.get_by_text("Fernly charges per seat on its Pro plan.")).to_be_visible(timeout=60_000)
    expect(answers.get_by_text("Checked: no price advice")).to_be_visible()
    followups.get_by_label("Ask about the evidence").fill("What should I charge?")
    followups.get_by_role("button", name="Ask").click()
    expect(answers.get_by_text("I don't suggest a price for your product", exact=False)).to_be_visible()
    expect(answers.get_by_text("Checked: no price advice")).to_have_count(1)  # the pointer has no tag

    # What the run used, follow-ups included (#43): folded to one line, opened to its tables.
    usage = page.locator("details", has=page.get_by_text("Usage", exact=True))
    expect(usage.locator("summary")).to_contain_text("model calls")
    usage.locator("summary").click()
    expect(usage.get_by_role("table", name="Models").get_by_role("cell", name="fake-model")).to_be_visible()
    expect(
        usage.get_by_role("table", name="Tools").get_by_role("cell", name="answer_from_evidence")
    ).to_be_visible()

    # The two pages that disagree make one review card, left in doubt; the founder trusts the FAQ page. The
    # matrix keeps both claims conflicting, with the founder's pick noted.
    card = page.get_by_role("listitem", name=re.compile("^Review card: Fernly"))
    expect(card.get_by_role("radio", name=re.compile("Leave in doubt"))).to_be_checked(timeout=30_000)
    card.get_by_role("radio", name=re.compile("2,500 conversations")).click()  # checked once it is saved
    expect(card.get_by_role("radio", name=re.compile("2,500 conversations"))).to_be_checked()
    # The pick sits behind each conflicting label, with the reason (#44).
    for why in matrix.get_by_role("button", name="conflicting, show details").all():
        why.click()
    expect(matrix.get_by_text("Your pick on its review card; not verified by the agent")).to_be_visible()
    expect(matrix.get_by_text("Not your pick on its review card")).to_be_visible()

    # Competitor confirmation was the human checkpoint; review has no second sign-off step.
    expect(page.get_by_role("region", name="Follow-up questions")).to_be_visible()
    expect(page.get_by_role("region", name="Human checkpoint")).to_have_count(0)
    expect(page.get_by_role("button", name="I've reviewed this")).to_have_count(0)

    # Run history (#33): from a new run, the finished run opens again from the list, as a reload shows it.
    history = page.get_by_role("navigation", name="Your runs")
    history.get_by_role("link", name="New run").click()
    expect(page.get_by_label("Your product and customers")).to_be_visible()
    expect(page.get_by_role("region", name="Evidence matrix")).to_have_count(0)
    history.get_by_role("button", name=re.compile("^An AI support agent for SaaS")).click()
    expect(page.get_by_role("region", name="Evidence matrix")).to_have_count(0)
    page.get_by_role("button", name="Advanced").click()
    expect(page.get_by_role("region", name="Evidence matrix")).to_be_visible()
    reopened_card = page.get_by_role("listitem", name=re.compile("^Review card: Fernly"))
    expect(reopened_card.get_by_role("radio", name=re.compile("2,500 conversations"))).to_be_checked()


def test_founder_sees_the_main_agent_s_steps_and_a_timer_while_it_proposes_competitors(
    live_app: str, page: Page, fake_llm: FakeLLM
) -> None:
    release = threading.Event()
    turns = tool_turns([("search_knowledge_base", {"query": "support"})])

    def held(body: dict) -> dict:
        """After its directory search the model thinks until the test has looked at the page."""
        reply = turns(body)
        if "tool_calls" not in reply:
            release.wait(30)
        return reply

    fake_llm.script = held
    try:
        page.goto(live_app)
        page.get_by_label("Your product and customers").fill("An AI support agent for SaaS companies")
        page.get_by_role("button", name="Find competitors").click()

        steps = page.get_by_role("region", name="Finding competitors")
        expect(
            steps.get_by_role("listitem").filter(has_text="Searching the company directory: support")
        ).to_be_visible(timeout=30_000)
        expect(steps.get_by_role("timer", name="Elapsed time")).to_have_text(re.compile(r"^\d+:\d\d$"))
    finally:
        release.set()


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
