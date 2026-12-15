"""Run seam: the main agent names the sentence numbers that back a claim, and code copies the quote."""

from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.pages import PAGE_CHARS, excerpt
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    Pages,
    is_page_reader_request,
    main_and_evaluator,
    start_run,
    tool_call,
    tool_steps,
)

PAGE = """<html><body><h1>Pricing</h1>
<p>Plans for every team. Cancel any time!</p>
<table><tr><th>Plan</th><th>Price</th></tr>
<tr><td>Pro</td><td>$49&nbsp;per seat – “billed monthly”</td></tr></table>
</body></html>"""
# The page's own characters: a non-breaking space, an en dash and curly quotes.
PRO_ROW = "| Pro | $49 per seat – “billed monthly” |"


class Records:
    """A main agent that records one claim from the page it was shown, then ends its turn. The claim names
    its `sentences`, or gives a `quote` that the fake model cites by number (`cited` in conftest.py)."""

    def __init__(self, **claim: object) -> None:
        self.claim = claim
        self.shown: list[str] = []  # the page text in each task the main agent was given

    def __call__(self, body: dict) -> dict:
        if any(m.get("role") == "tool" for m in body["messages"]):
            return {"content": "Done."}
        self.shown.append(
            "\n".join(str(m.get("content")) for m in body["messages"] if m.get("role") == "user")
        )
        return {"tool_calls": [tool_call("record_claim", self.claim)]}  # a quote is cited by the fake


def _run(settings: Settings, fake_llm: FakeLLM, main: Callable[[dict], dict]) -> dict:
    fake_llm.script = main_and_evaluator(main)
    with TestClient(create_app(settings)) as client:
        return start_run(client)


def test_the_agent_reads_numbered_sentences_and_the_quote_is_copied_word_for_word(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PAGE)
    main = Records(
        company="Fernly", plan="Pro", kind="price", value_text="$49 per seat", quote="Pro $49 per seat"
    )
    run = _run(settings, fake_llm, main)

    [shown] = main.shown
    assert "[1] # Pricing" in shown
    assert "[2] Plans for every team." in shown
    assert "[3] Cancel any time!" in shown
    assert f"] {PRO_ROW}" in shown  # a table row stays one readable sentence
    [claim] = run["claims"]
    assert claim["quote"] == PRO_ROW
    assert claim["label"] == "verified", claim


def _told(fake_llm: FakeLLM) -> list[str]:
    """What the tools answered the agents."""
    return [str(m["content"]) for r in fake_llm.requests for m in r["messages"] if m.get("role") == "tool"]


def _read_by_a_reader(fake_llm: FakeLLM) -> set[str]:
    """The pages that page readers were given (read_page hands each page to one, #37)."""
    return {
        str(m["content"])
        for r in fake_llm.requests
        if is_page_reader_request(r)
        for m in r["messages"]
        if m.get("role") == "user"
    }


def test_a_sentence_number_not_on_the_page_is_refused_and_no_claim_is_recorded(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PAGE)
    main = Records(company="Fernly", plan="Pro", kind="price", value_text="$49 per seat", sentences=[99])
    run = _run(settings, fake_llm, main)

    assert [c["reason"] for c in run["claims"]] == ["No price was recorded from the page"]
    assert any("Sentence 99 is not on that page" in t for t in _told(fake_llm)), _told(fake_llm)


def test_sentences_that_are_not_next_to_each_other_are_refused(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """The quote must be one run of the page's text, so the citation panel can highlight it."""
    pages.add(PRICING_URL, PAGE)
    main = Records(company="Fernly", plan="Pro", kind="price", value_text="$49 per seat", sentences=[2, 5])
    run = _run(settings, fake_llm, main)

    assert [c["reason"] for c in run["claims"]] == ["No price was recorded from the page"]
    assert any("next to each other" in t for t in _told(fake_llm)), _told(fake_llm)


def test_a_sentence_that_does_not_hold_the_claims_number_ends_unknown(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    """The agent names a real sentence, but the wrong one: the number check still catches it."""
    pages.add(PRICING_URL, PAGE)
    fake_nli.entailment = lambda premise, hypothesis: 0.99
    main = Records(
        company="Fernly", plan="Pro", kind="price", value_text="$49 per seat", quote="Cancel any time!"
    )
    run = _run(settings, fake_llm, main)

    [claim] = run["claims"]
    assert claim["quote"] == "Cancel any time!"
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Source does not support the claim"
    assert claim["support_check"]["numbers_match"] is False


def test_a_sentence_that_does_not_support_the_claim_ends_unknown(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, PAGE)
    fake_nli.entailment = lambda premise, hypothesis: 0.05
    main = Records(
        company="Fernly",
        plan="Pro",
        kind="price",
        value_text="$49 per seat, billed annually",
        quote="Pro $49",
    )
    run = _run(settings, fake_llm, main)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Source does not support the claim"
    assert claim["support_check"] == {
        "quote_found": True,
        "numbers_match": True,
        "nli_score": 0.05,
        "value_in_quote": None,
    }


def test_a_quote_of_several_sentences_is_on_the_saved_page_the_citation_panel_shows(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """The panel highlights the quote where it finds it in the saved page text (`findQuote` in the web app
    ignores runs of whitespace), so a quote of a table's header and a row must be that text."""
    pages.add(PRICING_URL, PAGE)
    main = Records(company="Fernly", plan="Pro", kind="price", value_text="$49 per seat", sentences=[4, 5])
    fake_llm.script = main_and_evaluator(main)
    with TestClient(create_app(settings)) as client:
        run = start_run(client)
        [claim] = run["claims"]
        page = client.get(f"/api/runs/{run['id']}/sources/{claim['source']['id']}/page").json()["text"]

    assert claim["quote"] == f"| Plan | Price |\n| --- | --- |\n{PRO_ROW}"
    assert claim["quote"] in page
    assert claim["label"] == "verified", claim


def _long_page() -> str:
    """A pricing page far longer than the agent is shown: filler around one price, deep in the page."""
    filler = "".join(
        f"<p>Our story, chapter {n}: we love helping support teams every day.</p>" for n in range(600)
    )
    return f"<html><body><h1>Pricing</h1>{filler}<p>Growth costs $79 per month.</p>{filler}</body></html>"


def test_a_long_page_is_cut_to_its_price_sentences_and_keeps_their_numbers(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A free model tier caps tokens per minute, so a whole long page is never sent (#36). The sentences
    that state a price, with their neighbours, keep their own numbers, so a claim still cites them."""
    pages.add(PRICING_URL, _long_page())
    price_number = 602  # [1] is the heading, then 600 filler sentences
    main = Records(
        company="Fernly", plan="Growth", kind="price", value_text="$79 per month", sentences=[price_number]
    )
    run = _run(settings, fake_llm, main)

    [shown] = main.shown
    assert len(shown) < PAGE_CHARS + 2_000  # the task's own words come on top of the page
    assert f"[{price_number}] Growth costs $79 per month." in shown
    assert "[1] # Pricing" in shown
    assert "sentences left out" in shown  # the agent is told the page was cut
    [claim] = run["claims"]
    assert claim["quote"] == "Growth costs $79 per month."
    assert claim["label"] == "verified", claim


def test_a_cut_page_never_passes_the_limit_even_with_many_gaps() -> None:
    """Every other sentence states a price, so the cut leaves a gap marker between most kept lines."""
    text = "\n".join(
        f"Plan {n} costs ${n} per month." if n % 3 == 0 else f"Story line {n} about the team."
        for n in range(3_000)
    )
    shown = excerpt(text, 4_000)
    assert len(shown) <= 4_000
    assert "[4] Plan 3 costs $3 per month." in shown
    assert "sentences left out" in shown


def test_a_long_page_opened_with_read_page_is_cut_too(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    faq = pages.add("https://fernly.example/faq", _long_page())
    pages.add(PRICING_URL, PAGE)
    fake_llm.script = main_and_evaluator(tool_steps(("read_page", {"url": faq})))
    with TestClient(create_app(settings)) as client:
        start_run(client)

    [opened] = [t for t in _read_by_a_reader(fake_llm) if faq in t]
    assert len(opened) < PAGE_CHARS + 1_000
    assert "[602] Growth costs $79 per month." in opened


def test_a_page_opened_with_read_page_is_numbered_and_a_claim_from_it_is_quoted_from_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    faq = pages.add("https://fernly.example/faq", "<p>Seats are added any time. Team costs $99 per seat.</p>")
    pages.add(PRICING_URL, PAGE)
    claim = {"company": "Fernly", "plan": "Team", "kind": "price", "value_text": "$99 per seat"}
    fake_llm.script = main_and_evaluator(
        tool_steps(
            ("read_page", {"url": faq}), ("record_claim", {**claim, "sentences": [2], "source_url": faq})
        )
    )
    with TestClient(create_app(settings)) as client:
        run = start_run(client)

    [opened] = [t for t in _read_by_a_reader(fake_llm) if faq in t]
    assert "[1] Seats are added any time.\n[2] Team costs $99 per seat." in opened
    [team] = [c for c in run["claims"] if c["plan"] == "Team"]
    assert team["quote"] == "Team costs $99 per seat."
    assert team["source"]["url"] == faq
    assert team["label"] == "verified", team
