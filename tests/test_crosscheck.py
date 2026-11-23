"""Cross-check rules and the send-back limit (ticket #6), through the Run seam.

The evaluator agent follows fixed rules, run by code, for when to look for another source. Each test
saves the pages, scripts the main agent, answers the web search with a fake Tavily, and checks whether the
search ran (`fake_web.calls_to("/search")`), what the progress stream shows and what the claims say."""

from __future__ import annotations

import json
from dataclasses import replace

from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.limits import RunLimits
from pricing_agent.runs import SENT_BACK
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_HTML,
    PRICING_URL,
    FakeLLM,
    FakeWeb,
    Pages,
    Script,
    main_and_evaluator,
    read_progress,
    tool_steps,
    with_fake_tavily,
)
from tests.conftest import start_run as _run

G2_URL = "https://g2.example/products/fernly/pricing"
BLOG_URL = "https://blog.example/fernly-review"
PLANS_URL = "https://fernly.example/plans"
OTHER_PLANS_URL = "https://fernly.example/enterprise"
FAQ_URL = "https://fernly.example/faq"

G2_QUOTE = "Fernly Enterprise starts at $199 per month."


def _price(plan: str, value_text: str, quote: str, source_url: str | None = None) -> tuple:
    args = {"company": "Fernly", "plan": plan, "kind": "price", "value_text": value_text, "quote": quote}
    if source_url:
        args["source_url"] = source_url
    return ("record_claim", args)


def _read(url: str) -> tuple:
    return ("read_page", {"url": url})


def _dated(body: str, day: str | None) -> str:
    meta = f'<meta property="article:modified_time" content="{day}">' if day else ""
    return f"<html><head>{meta}</head><body>{body}</body></html>"


def _hits(*urls: str) -> list[dict]:
    return [{"title": url, "url": url, "content": ""} for url in urls]


def _searching(settings: Settings, fake_web: FakeWeb, *urls: str) -> Settings:
    return with_fake_tavily(settings, fake_web, _hits(*urls))


def _main(first: Script, sent_back: Script) -> Script:
    """The main agent: `first` on a saved page, `sent_back` when the evaluator agent sent a claim back."""

    def script(body: dict) -> dict:
        return (sent_back if SENT_BACK in str(body.get("messages", [])) else first)(body)

    return script


def _by_plan(**claims: tuple) -> Script:
    """A main agent sent a claim back: it records the one claim that names the plan its task is about."""

    def script(body: dict) -> dict:
        task = str(body.get("messages", []))
        plan = next(p for p in claims if f"the {p} price" in task)
        return tool_steps(claims[plan])(body)

    return script


def _after_send_back(*steps: tuple) -> Script:
    return tool_steps(*steps)


def _third_party_enterprise(pages: Pages) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(G2_URL, _dated(f"<p>{G2_QUOTE}</p>", "2026-11-01"))


def test_an_official_supported_claim_is_not_cross_checked(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        tool_steps(_price("Pro", "$49 per seat / month", "$49 per seat / month, billed monthly"))
    )
    with TestClient(create_app(_searching(settings, fake_web, PLANS_URL))) as client:
        run = _run(client)

    assert [c["label"] for c in run["claims"]] == ["verified"]
    assert fake_web.calls_to("/search") == []
    assert run["claims"][0]["rounds_used"] == 1


def test_a_claim_only_the_company_makes_is_not_cross_checked(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    pages.add(PRICING_URL, "<html><body><p>Fernly is the number one AI support agent.</p></body></html>")
    claim = {
        "company": "Fernly",
        "kind": "basic",
        "value_text": "number one AI support agent",
        "quote": "Fernly is the number one AI support agent.",
    }
    fake_llm.script = main_and_evaluator(tool_steps(("record_claim", claim)))
    with TestClient(create_app(_searching(settings, fake_web, PLANS_URL))) as client:
        run = _run(client)

    assert [c["label"] for c in run["claims"]] == ["company-claimed"]
    assert fake_web.calls_to("/search") == []


def test_a_third_party_only_claim_looks_for_another_source_and_a_source_that_agrees_sends_nothing_back(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    _third_party_enterprise(pages)
    pages.add(BLOG_URL, _dated("<p>Fernly Enterprise: $199 per month.</p>", "2026-11-02"))
    fake_llm.script = main_and_evaluator(
        tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL))
    )
    with TestClient(create_app(_searching(settings, fake_web, G2_URL, BLOG_URL))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    assert len(fake_web.calls_to("/search")) == 1
    assert not [e for e in events if e["step"] == "sentback"]
    [claim] = run["claims"]
    assert claim["label"] == "unknown"  # one more third-party page does not settle a price
    assert claim["rounds_used"] == 2  # the page it came from, and the other source


def test_another_source_that_disagrees_sends_the_claim_back_once_and_the_main_agent_reads_it(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    _third_party_enterprise(pages)
    pages.add(PLANS_URL, _dated("<p>Fernly Enterprise: $249 per month.</p>", "2026-11-05"))
    fake_llm.script = main_and_evaluator(
        _main(
            tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL)),
            _after_send_back(_price("Enterprise", "$249 per month", "Fernly Enterprise: $249 per month.")),
        )
    )
    with TestClient(create_app(_searching(settings, fake_web, PLANS_URL))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    by_value = {c["value_text"]: c for c in run["claims"]}
    third_party = by_value["$199 per month"]
    sent_back = [e for e in events if e["step"] == "sentback"]
    assert [e["claim_id"] for e in sent_back] == [third_party["id"]]
    assert "$249 per month" in sent_back[0]["caption"]
    assert by_value["$249 per month"]["label"] == "verified"  # the official page now says so
    assert by_value["$249 per month"]["source"]["url"] == PLANS_URL
    assert "the official page says $249 per month" in third_party["reason"]
    assert third_party["rounds_used"] == 2


def test_a_claim_is_sent_back_at_most_once_however_many_sources_disagree(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    _third_party_enterprise(pages)
    pages.add(PLANS_URL, _dated("<p>Fernly Enterprise: $249 per month.</p>", "2026-11-05"))
    pages.add(OTHER_PLANS_URL, _dated("<p>Fernly Enterprise: $299 per month.</p>", "2026-11-06"))
    fake_llm.script = main_and_evaluator(
        _main(
            tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL)),
            _after_send_back(_price("Enterprise", "$249 per month", "Fernly Enterprise: $249 per month.")),
        )
    )
    with TestClient(create_app(_searching(settings, fake_web, PLANS_URL, OTHER_PLANS_URL))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    assert len([e for e in events if e["step"] == "sentback"]) == 1
    assert "$299 per month" not in {c["value_text"] for c in run["claims"]}  # refused: never recorded


def test_a_new_claim_gets_its_own_send_back(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(
        G2_URL,
        _dated(
            "<p>Fernly Enterprise starts at $199 per month.</p><p>Fernly Team costs $29 per month.</p>", None
        ),
    )
    pages.add(
        PLANS_URL,
        _dated("<p>Fernly Enterprise: $249 per month.</p><p>Fernly Team: $39 per month.</p>", "2026-11-05"),
    )
    fake_llm.script = main_and_evaluator(
        _main(
            tool_steps(
                _read(G2_URL),
                _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL),
                _price("Team", "$29 per month", "Fernly Team costs $29 per month.", G2_URL),
            ),
            _by_plan(
                Enterprise=_price("Enterprise", "$249 per month", "Fernly Enterprise: $249 per month."),
                Team=_price("Team", "$39 per month", "Fernly Team: $39 per month."),
            ),
        )
    )
    with TestClient(create_app(_searching(settings, fake_web, PLANS_URL))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    sent_back = {e["claim_id"] for e in events if e["step"] == "sentback"}
    by_value = {c["value_text"]: c["id"] for c in run["claims"]}
    assert sent_back == {by_value["$199 per month"], by_value["$29 per month"]}


def test_official_pages_that_conflict_look_for_another_source(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    pages.add(PRICING_URL, _dated("<p>Pro: $49 per seat / month.</p>", "2026-11-01"))
    pages.add(FAQ_URL, _dated("<p>Pro: $59 per seat / month.</p>", "2026-11-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _read(FAQ_URL),
            _price("Pro", "$49 per seat / month", "Pro: $49 per seat / month."),
            _price("Pro", "$59 per seat / month", "Pro: $59 per seat / month.", FAQ_URL),
        )
    )
    with TestClient(create_app(_searching(settings, fake_web, G2_URL))) as client:
        run = _run(client)

    assert {c["label"] for c in run["claims"]} == {"conflicting"}
    assert len(fake_web.calls_to("/search")) >= 1


def test_a_page_that_will_not_open_looks_for_another_source(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    pages.add_refusal(PRICING_URL, "Needs login")
    pages.add_archived_copy(PRICING_URL, PRICING_HTML, "20250503120000")
    fake_llm.script = main_and_evaluator(
        tool_steps(_price("Pro", "$49 per seat / month", "$49 per seat / month, billed monthly"))
    )
    with TestClient(create_app(_searching(settings, fake_web, G2_URL))) as client:
        run = _run(client)

    assert [c["source"]["source_type"] for c in run["claims"]] == ["archived copy"]
    assert len(fake_web.calls_to("/search")) == 1


def test_an_old_date_looks_for_a_newer_source_and_an_older_page_is_not_evidence(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(G2_URL, _dated(f"<p>{G2_QUOTE}</p>", "2020-01-01"))
    pages.add(BLOG_URL, _dated("<p>Fernly Enterprise: $149 per month.</p>", "2019-01-01"))
    fake_llm.script = main_and_evaluator(
        tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL))
    )
    with TestClient(create_app(_searching(settings, fake_web, BLOG_URL))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    assert len(fake_web.calls_to("/search")) == 1
    assert not [e for e in events if e["step"] == "sentback"]  # the other page is older: no newer evidence


def test_a_missing_date_looks_for_a_newer_source_and_a_dated_page_that_disagrees_is_evidence(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    pages.add(G2_URL, _dated(f"<p>{G2_QUOTE}</p>", None))
    pages.add(BLOG_URL, _dated("<p>Fernly Enterprise: $149 per month.</p>", "2019-01-01"))
    fake_llm.script = main_and_evaluator(
        _main(
            tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL)),
            tool_steps(_price("Enterprise", "$149 per month", "Fernly Enterprise: $149 per month.")),
        )
    )
    with TestClient(create_app(_searching(settings, fake_web, BLOG_URL))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    assert len([e for e in events if e["step"] == "sentback"]) == 1


def test_a_claim_that_has_used_its_search_rounds_ends_unknown_with_the_reason(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    _third_party_enterprise(pages)
    pages.add(PLANS_URL, _dated("<p>Fernly Enterprise: $249 per month.</p>", "2026-11-05"))
    fake_llm.script = main_and_evaluator(
        tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL))
    )
    limited = replace(_searching(settings, fake_web, PLANS_URL), run_limits=RunLimits(max_rounds_per_claim=1))
    with TestClient(create_app(limited)) as client:
        run = _run(client)

    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"].startswith("Search round cap reached")
    assert claim["rounds_used"] == 1


def test_a_search_that_fails_leaves_the_claim_as_it_was(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    _third_party_enterprise(pages)
    fake_web.add("/search", json.dumps({"error": "down"}), status=500)
    fake_llm.script = main_and_evaluator(
        tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL))
    )
    with TestClient(create_app(with_fake_tavily(settings, fake_web))) as client:
        run = _run(client)

    assert run["status"] == "done"
    [claim] = run["claims"]
    assert claim["label"] == "unknown"
    assert claim["reason"].startswith("Third-party only")


def test_a_claim_the_quote_does_not_support_is_not_cross_checked(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    _third_party_enterprise(pages)
    fake_llm.script = main_and_evaluator(
        tool_steps(
            _read(G2_URL), _price("Enterprise", "$199 per month", "Fernly Enterprise is free.", G2_URL)
        )
    )
    with TestClient(create_app(_searching(settings, fake_web, PLANS_URL))) as client:
        run = _run(client)

    assert [c["label"] for c in run["claims"]] == ["unknown"]
    assert fake_web.calls_to("/search") == []


def test_a_page_that_names_the_plan_without_a_price_is_not_evidence_against_the_claim(
    settings: Settings, fake_llm: FakeLLM, pages: Pages, fake_web: FakeWeb
) -> None:
    _third_party_enterprise(pages)
    pages.add(PLANS_URL, _dated("<p>Fernly Enterprise includes 5 seats.</p>", "2026-11-05"))
    fake_llm.script = main_and_evaluator(
        tool_steps(_read(G2_URL), _price("Enterprise", "$199 per month", G2_QUOTE, G2_URL))
    )
    with TestClient(create_app(_searching(settings, fake_web, PLANS_URL))) as client:
        run = _run(client)
        events, _ = read_progress(client, run["id"])

    assert len(fake_web.calls_to("/search")) == 1
    assert not [e for e in events if e["step"] == "sentback"]
