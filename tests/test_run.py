"""Run seam: start a run through the API and check the evidence matrix that comes out."""

from __future__ import annotations

import json
import threading
from datetime import datetime

import psycopg
import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.pages import needs_javascript
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_HTML,
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    Pages,
    is_evaluator_request,
    main_and_evaluator,
    pricing_page_and_model,
    record_claim_then_stop,
    tool_call,
    tool_steps,
)
from tests.conftest import start_run as _run


def test_a_price_whose_quote_is_on_the_page_is_verified_with_a_citation(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert run["status"] == "done", run
    [claim] = run["claims"]
    assert claim["company"] == "Fernly"
    assert claim["value_text"] == "$49 per seat / month"
    assert claim["label"] == "verified"
    assert claim["citation"] == 1
    assert claim["source"]["url"] == PRICING_URL
    assert "source_url" not in claim


def test_a_claim_carries_its_source_details_for_the_citation_panel(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    source = run["claims"][0]["source"]
    assert source["url"] == PRICING_URL
    assert source["source_type"] == "official"
    assert source["access_state"] == "readable"
    assert source["has_saved_page"] is True
    assert datetime.fromisoformat(source["read_at"]).tzinfo is not None


def test_the_saved_page_of_a_citation_can_be_read_by_the_runs_owner_only(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    app = create_app(settings)
    with TestClient(app) as owner, TestClient(app) as stranger:
        run = _run(owner)
        source_id = run["claims"][0]["source"]["id"]
        path = f"/api/runs/{run['id']}/sources/{source_id}/page"

        res = owner.get(path)
        assert res.status_code == 200
        assert PRICING_QUOTE in res.json()["text"]
        assert "<" not in res.json()["text"]  # cleaned text only, never the raw HTML
        assert stranger.get(path).status_code == 404


def test_an_unreachable_source_has_no_saved_page(settings: Settings, fake_llm: FakeLLM) -> None:
    with TestClient(create_app(settings)) as client:
        run = _run(client, url="https://missing.example/pricing")
        source = run["claims"][0]["source"]
        res = client.get(f"/api/runs/{run['id']}/sources/{source['id']}/page")

    assert source["access_state"] == "unreachable"
    assert source["has_saved_page"] is False
    assert res.status_code == 404


def test_the_evaluator_agent_checks_the_quote_supports_the_claim_and_the_nli_score_is_kept(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    # Reworded, so not word for word in the quote: the NLI model decides (ADR 0008).
    pricing_page_and_model(pages, fake_llm, value_text="$49 a seat each month")
    fake_nli.entailment = lambda premise, hypothesis: 0.93
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["label"] == "verified"
    assert claim["support_check"] == {
        "quote_found": True,
        "numbers_match": True,
        "nli_score": 0.93,
        "value_in_quote": None,
    }
    [nli_request] = fake_nli.requests
    assert nli_request["inputs"]["text"] == PRICING_QUOTE
    assert "$49 a seat each month" in nli_request["inputs"]["text_pair"]
    assert any(is_evaluator_request(r) for r in fake_llm.requests)


def test_the_main_agent_keeps_working_while_the_evaluator_agent_checks_a_claim(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    """Delegation must not block in the app's mode: the support check waits until the main agent has ended
    its turn. If handing a claim to the evaluator agent blocked the main agent, this would never happen."""
    pages.add(PRICING_URL, PRICING_HTML)
    main_turn_ended = threading.Event()
    record = record_claim_then_stop(
        company="Fernly", plan="Pro", kind="price", value_text="$49 a seat each month", quote=PRICING_QUOTE
    )

    def main(body: dict) -> dict:
        reply = record(body)
        if "content" in reply:
            main_turn_ended.set()
        return reply

    fake_llm.script = main_and_evaluator(main)
    waited: list[bool] = []
    fake_nli.before_answer = lambda: waited.append(main_turn_ended.wait(timeout=20))
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert waited == [True]
    assert run["claims"][0]["label"] == "verified"


def test_a_claim_the_evaluator_agent_never_checks_is_unknown_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(
            company="Fernly", plan="Pro", kind="price", value_text="$49 per seat / month", quote=PRICING_QUOTE
        ),
        evaluator=lambda body: {"content": "Looks fine to me."},
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "The evaluator agent did not check the claim"
    assert claim["support_check"] is None
    assert fake_nli.requests == []


def test_the_main_agent_cannot_run_the_support_check_itself(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    """The main agent is not given check_support (#37: no tool it never uses rides in its requests), and a
    call to it anyway labels nothing."""
    record = record_claim_then_stop(
        company="Fernly", plan="Pro", kind="price", value_text="$49 per seat / month", quote=PRICING_QUOTE
    )
    offered: list[set[str]] = []

    def main(body: dict) -> dict:
        offered.append({t["function"]["name"] for t in body.get("tools", [])})
        tool_results = [m for m in body["messages"] if m.get("role") == "tool"]
        if len(tool_results) == 1:  # after record_claim: try to label the claim without the evaluator agent
            claim_id = json.loads(tool_results[0]["content"])["claim_id"]
            return {"tool_calls": [tool_call("check_support", {"claim_id": claim_id})]}
        return record(body)

    fake_llm.script = main_and_evaluator(main, evaluator=lambda body: {"content": "Not checking."})
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert offered and all("check_support" not in tools for tools in offered)
    assert run["claims"][0]["label"] == "unknown"
    assert fake_nli.requests == []


def test_a_quote_that_does_not_support_its_claim_gives_unknown_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    """Planted trap: the quote is on the page, but it says billed monthly, not the claimed annual billing."""
    pricing_page_and_model(pages, fake_llm, value_text="billed annually", quote=PRICING_QUOTE)
    fake_nli.entailment = lambda premise, hypothesis: 0.08
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Source does not support the claim"
    assert claim["support_check"] == {
        "quote_found": True,
        "numbers_match": True,
        "nli_score": 0.08,
        "value_in_quote": None,
    }


def test_a_per_month_price_on_a_yearly_view_is_stored_as_billed_yearly(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """The page opens on its yearly view, so "$18 per month" is billed yearly ($216/year), even though the
    model says monthly (Chatfuel pilot, 2026-12-16)."""
    pages.add(
        PRICING_URL,
        "<html><body><h1>Pricing</h1><div class='plan'><h2>Pro</h2><p>$18 per month</p>"
        "<p>Billed yearly, $216/year</p></div></body></html>",
    )
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(
            company="Fernly",
            plan="Pro",
            kind="price",
            value_text="$18 per month",
            unit="month",
            billing="monthly",
            quote="$18 per month",
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["billing"] == "annual"
    assert claim["label"] == "verified"


def test_a_quote_with_a_different_price_never_verifies_the_claim_even_if_the_nli_model_agrees(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    """NLI models are weak on numbers, so code compares them: "$49" must never verify "$39"."""
    pricing_page_and_model(pages, fake_llm, value_text="$39 per seat / month", quote=PRICING_QUOTE)
    fake_nli.entailment = lambda premise, hypothesis: 0.99
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Source does not support the claim"
    assert claim["support_check"]["numbers_match"] is False


def test_the_same_amount_written_differently_still_matches(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pages.add(PRICING_URL, "<p>Business: $1,200.00 per year</p>")
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(
            company="Fernly",
            plan="Business",
            kind="price",
            value_text="$1200 per year",
            quote="Business: $1,200.00 per year",
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["label"] == "verified"
    assert claim["support_check"]["numbers_match"] is True


def test_a_claim_citing_a_sentence_the_page_lacks_is_refused_and_never_reaches_the_nli_model(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    """A made-up quote has no sentence number on the page; more cases in test_quotes.py."""
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(
            company="Fernly", plan="Pro", kind="price", value_text="$49 per seat / month", sentences=[42]
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert [c["reason"] for c in run["claims"]] == ["No price was recorded from the page"]
    assert fake_nli.requests == []


def test_when_the_nli_provider_fails_the_claim_is_unknown_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm, value_text="$49 a seat each month")

    def broken(premise: str, hypothesis: str) -> float:
        raise RuntimeError("model crashed")

    fake_nli.entailment = broken
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert run["status"] == "done"
    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"] == "The support check could not run"


def test_the_model_reads_the_saved_page(settings: Settings, fake_llm: FakeLLM, pages: Pages) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        _run(client)

    first_prompt = str(fake_llm.requests[0]["messages"])
    assert PRICING_QUOTE in first_prompt


def test_the_run_survives_an_app_restart(settings: Settings, fake_llm: FakeLLM, pages: Pages) -> None:
    pricing_page_and_model(pages, fake_llm)
    with TestClient(create_app(settings)) as client:
        run = _run(client)
        cookies = dict(client.cookies)

    with TestClient(create_app(settings), cookies=cookies) as fresh:
        again = fresh.get(f"/api/runs/{run['id']}").json()
    assert again["claims"] == run["claims"]


def test_a_visitor_cannot_see_another_visitors_run(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pricing_page_and_model(pages, fake_llm)
    app = create_app(settings)
    with TestClient(app) as owner, TestClient(app) as stranger:
        run = _run(owner)
        assert stranger.get(f"/api/runs/{run['id']}").status_code == 404


def test_a_page_that_cannot_be_read_gives_an_unknown_price_with_the_reason(
    settings: Settings, fake_llm: FakeLLM
) -> None:
    with TestClient(create_app(settings)) as client:
        run = _run(client, url="https://missing.example/pricing")

    assert run["status"] == "done"
    [claim] = run["claims"]
    assert claim["company"] == "missing.example"
    assert claim["kind"] == "price"
    assert claim["label"] == "unknown"
    assert claim["reason"] == "Page could not be read: no saved copy of it"
    assert claim["source"]["access_state"] == "unreachable"
    assert fake_llm.requests == []


def test_a_javascript_shell_with_only_its_menu_and_an_enable_javascript_line_counts_as_javascript_only(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A shell page has some text (a menu, a footer, "Please enable JavaScript"), none of the page's own."""
    url = pages.add(
        "https://shell.example/pricing",
        "<html><body><nav><a href='/'>Home</a> <a href='/pricing'>Pricing</a> <a href='/in'>Log in</a></nav>"
        "<noscript>You need to enable JavaScript to run this app.</noscript><div id='root'></div>"
        "<footer>© 2026 Shell Inc. Privacy Terms</footer></body></html>",
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client, url=url)

    [claim] = run["claims"]
    assert claim["source"]["access_state"] == "javascript only"
    assert fake_llm.requests == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", True),
        ("Home Pricing Log in\n\nPlease enable JavaScript to continue.", True),
        ("Home Pricing Log in\n\nPro: $49 per seat / month. Please enable JavaScript for the chat.", False),
        ("Pricing\n\nContact us for a quote.", False),  # short, but no JavaScript line: an agent reads it
        (" ".join(["word"] * 60) + " Please enable JavaScript for the best experience.", False),
    ],
)
def test_needs_javascript(text: str, expected: bool) -> None:
    assert needs_javascript(text) is expected


def test_needs_javascript_reads_the_ask_in_a_noscript_tag() -> None:
    """The page text leaves `<noscript>` out, so the ask for JavaScript is read from the raw HTML."""
    html = "<nav>Home Pricing Log in</nav><noscript>You need to enable JavaScript to run this app.</noscript>"
    assert needs_javascript("Home Pricing Log in", html) is True
    assert needs_javascript("Home Pricing Log in", "<nav>Home Pricing Log in</nav>") is False


def test_a_page_with_no_text_without_javascript_gives_an_unknown_price_and_no_model_reads_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A real run read HubSpot's pricing page as 56 KB of HTML and no text (the prices are drawn by
    JavaScript). The main agent got an empty page, found nothing, and HubSpot vanished from the results."""
    url = pages.add(
        "https://scripted.example/pricing",
        "<html><head><script>window.app = {};</script></head><body><div id='root'></div></body></html>",
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client, url=url)

    [claim] = run["claims"]
    assert (claim["company"], claim["kind"], claim["label"]) == ("scripted.example", "price", "unknown")
    assert "JavaScript" in claim["reason"]
    assert claim["source"]["access_state"] == "javascript only"
    assert fake_llm.requests == []


def test_a_competitor_whose_page_gives_no_claim_still_shows_with_an_unknown_price(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A competitor the founder confirmed is never left out of the results without a word."""
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(lambda body: {"content": "No prices on this page."})
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert (claim["kind"], claim["label"]) == ("price", "unknown")
    assert claim["reason"] == "No price was recorded from the page"
    assert claim["source"]["url"] == PRICING_URL


def test_the_same_price_recorded_twice_from_one_page_is_kept_once(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """A real run listed Zendesk's $19, $55 and $115 twice each: the main agent recorded them again, written
    "$19agent/month". The second record of a price already taken from the same page is refused."""
    pages.add(PRICING_URL, PRICING_HTML)
    pro = {"company": "Fernly", "plan": "Pro", "kind": "price", "billing": "monthly", "quote": PRICING_QUOTE}
    fake_llm.script = main_and_evaluator(
        tool_steps(
            ("record_claim", {**pro, "value_text": "$49 per seat / month"}),
            ("record_claim", {**pro, "plan": "Pro plan", "value_text": "$49seat/month"}),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    assert [c["value_text"] for c in run["claims"]] == ["$49 per seat / month"]
    main = [b for b in fake_llm.requests if not is_evaluator_request(b)]
    replies = [m["content"] for m in main[-1]["messages"] if m.get("role") == "tool"]
    assert "Already recorded" in replies[1], replies


def test_two_amounts_of_one_plan_with_different_units_are_both_kept(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    """The same number in another unit is another fact, not a repeat."""
    pages.add(PRICING_URL, "<p>Pro includes 1,000 contacts.</p><p>Pro includes 1,000 emails per month.</p>")
    pro = {"company": "Fernly", "plan": "Pro", "kind": "included", "inclusion": "usage"}
    contacts, emails = "Pro includes 1,000 contacts.", "Pro includes 1,000 emails per month."
    fake_llm.script = main_and_evaluator(
        tool_steps(
            ("record_claim", {**pro, "value_text": "1,000 contacts", "quote": contacts}),
            ("record_claim", {**pro, "value_text": "1,000 emails per month", "quote": emails}),
        )
    )
    with TestClient(create_app(settings)) as client:
        run = _run(client)

    kept = [c["value_text"] for c in run["claims"] if c["kind"] == "included"]
    assert kept == ["1,000 contacts", "1,000 emails per month"]


def test_a_run_cut_off_by_a_restart_ends_as_failed_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    with TestClient(create_app(settings)) as client:
        client.get("/api/runs/00000000-0000-0000-0000-000000000000")  # get a session cookie
        cookies = dict(client.cookies)
    run_id = "11111111-1111-1111-1111-111111111111"
    with psycopg.connect(settings.database_url) as conn:
        conn.execute(
            "INSERT INTO runs (id, session_id, product_description, status) VALUES (%s, %s, 'x', 'running')",
            (run_id, cookies["sid"]),
        )

    with TestClient(create_app(settings), cookies=cookies) as fresh:
        run = fresh.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "failed"
    assert run["error"] == "The server restarted before the run finished"
