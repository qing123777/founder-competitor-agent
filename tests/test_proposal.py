"""Run seam: the main agent proposes competitors from a description, and the founder confirms or edits them
before any price search starts."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.db import Database
from pricing_agent.limits import RunLimits
from pricing_agent.proposal import rank
from pricing_agent.settings import Settings
from tests.conftest import (
    PRICING_HTML,
    PRICING_QUOTE,
    PRICING_URL,
    FakeLLM,
    FakeNLI,
    FakeWeb,
    Pages,
    confirm,
    main_and_evaluator,
    propose,
    record_claim_then_stop,
    search_hits,
    tool_call,
    tool_turns,
    wait_for,
    web_company,
    web_proposal,
    with_fake_tavily,
)

SUPPORT_SMB_CONVERSATION = ["does:customer support", "customer:small businesses", "pricing_unit:conversation"]

TIDIO = web_company("Tidio", SUPPORT_SMB_CONVERSATION, what="AI customer service chatbot")
DESKLY = web_company("Deskly", SUPPORT_SMB_CONVERSATION)
FERNLY = web_company("Fernly", ["does:customer support", "customer:small businesses", "pricing_unit:seat"])
HELPWAVE = web_company("Helpwave", ["does:customer support", "customer:enterprise", "pricing_unit:seat"])
CHATTY = web_company("Chatty", ["does:customer support", "customer:agencies", "pricing_unit:credit"])
RINGO = web_company("Ringo", ["does:voice agent", "customer:agencies", "pricing_unit:conversation"])
QUILLNOTE = web_company("Quillnote", ["does:meeting notes", "customer:teams", "pricing_unit:seat"])
FOUND = [TIDIO, DESKLY, FERNLY, HELPWAVE, CHATTY, RINGO, QUILLNOTE]


@pytest.fixture
def searching(settings: Settings, fake_web: FakeWeb) -> Settings:
    """Web search returns the site of every company in `FOUND`."""
    return with_fake_tavily(settings, fake_web, search_hits(FOUND))


def _proposal_model(competitors: list[dict], product_tags: list[str] = SUPPORT_SMB_CONVERSATION):
    """The main agent searches the web, then proposes."""
    return web_proposal(product_tags, competitors)


def _tags(items: list[dict]) -> list[str]:
    return [f"{t['kind']}:{t['value']}" for t in items]


def test_a_description_yields_three_initial_proposals_and_keeps_more_ranked_candidates_to_expand(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    # The model names six companies web search found; code keeps the five that do customer support and
    # ranks them by shared tags. The three best are shown first, while the remaining ranked candidates are
    # kept for a no-search "show more" action.
    fake_llm.script = _proposal_model([DESKLY, TIDIO, FERNLY, RINGO, CHATTY, HELPWAVE])
    with TestClient(create_app(searching)) as client:
        run = propose(client, "An AI support agent for small SaaS businesses, priced per conversation")

    assert run["status"] == "awaiting_confirmation", run
    proposal = run["proposal"]
    assert _tags(proposal["product_tags"]) == SUPPORT_SMB_CONVERSATION
    names = [c["name"] for c in proposal["competitors"]]
    assert names == ["Deskly", "Tidio", "Fernly"]
    assert [c["name"] for c in proposal["alternatives"]] == ["Chatty", "Helpwave"]
    tidio = proposal["competitors"][1]
    assert tidio["origin"] == "web search"
    assert tidio["pricing_url"] == "https://tidio.example/pricing"
    assert tidio["what_it_does"] == "AI customer service chatbot"
    assert _tags(tidio["overlap"]) == SUPPORT_SMB_CONVERSATION
    fernly = proposal["competitors"][2]
    assert _tags(fernly["overlap"]) == ["does:customer support", "customer:small businesses"]
    assert proposal["note"] is None, "companies like the product were found, so nothing to warn about"
    assert run["claims"] == []
    [question] = run["direction_questions"]
    assert question["options"] == ["Deskly", "Tidio", "Fernly"]


def test_proposal_expands_until_three_links_answer_and_keeps_blocked_candidates_with_reasons(
    searching: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add_refusal(DESKLY["pricing_url"], "The site's robots.txt asks agents not to read this page")
    pages.add_refusal(TIDIO["pricing_url"], "Blocked by a bot check")
    for candidate in (FERNLY, HELPWAVE, CHATTY):
        pages.add(candidate["pricing_url"], "<p>Public pricing page</p>")

    initial = _proposal_model([DESKLY, TIDIO, FERNLY])
    expansion = tool_turns(
        [("search_web", {"query": "more AI support agent competitors"})],
        [
            (
                "propose_competitors",
                {
                    "product_tags": SUPPORT_SMB_CONVERSATION,
                    "competitors": [HELPWAVE, CHATTY],
                },
            )
        ],
    )

    def script(body: dict) -> dict:
        if "Find 8 to 10 additional competitors" in str(body.get("messages", [])):
            return expansion(body)
        return initial(body)

    fake_llm.script = script
    checked = replace(searching, preflight_candidates=True)
    with TestClient(create_app(checked)) as client:
        run = propose(client)

    proposal = run["proposal"]
    assert [candidate["name"] for candidate in proposal["competitors"]] == [
        "Fernly",
        "Helpwave",
        "Chatty",
    ]
    assert [
        (candidate["name"], candidate["access_reason"]) for candidate in proposal["blocked_candidates"]
    ] == [
        ("Deskly", "The site's robots.txt asks agents not to read this page"),
        ("Tidio", "Blocked by a bot check"),
    ]
    assert proposal["search_expansion_count"] == 1
    assert proposal["search_expansion_added"] == 2
    assert run["direction_questions"][0]["options"] == ["Fernly", "Helpwave", "Chatty"]
    assert run["claims"] == [], "the preflight opens links but does not extract or evaluate prices"


def test_proposal_preflight_keeps_a_terms_blocked_candidate_visible_without_opening_it(
    searching: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    restricted = {**TIDIO, "pricing_url": "https://www.tidio.com/pricing/"}
    for candidate in (FERNLY, HELPWAVE, CHATTY):
        pages.add(candidate["pricing_url"], "<p>Public pricing page</p>")
    fake_llm.script = _proposal_model([restricted, FERNLY, HELPWAVE, CHATTY])
    checked = replace(searching, preflight_candidates=True)

    with TestClient(create_app(checked)) as client:
        run = propose(client)

    proposal = run["proposal"]
    assert [candidate["name"] for candidate in proposal["competitors"]] == [
        "Fernly",
        "Helpwave",
        "Chatty",
    ]
    assert [
        (item["name"], item["pricing_url"], item["access_reason"]) for item in proposal["blocked_candidates"]
    ] == [
        (
            "Tidio",
            "https://www.tidio.com/pricing/",
            "The site's terms prohibit automated scraping or crawling",
        )
    ]


def test_search_expansion_finds_up_to_ten_new_candidates_and_cannot_repeat(
    searching: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    hits = [
        {
            "title": f"Candidate {i}: AI support agent",
            "url": f"https://candidate-{i}.example/",
            "content": "AI customer support for small businesses",
        }
        for i in range(1, 10)
    ]
    first_three = [TIDIO, DESKLY, FERNLY]  # shown first, so the new candidates all go to the alternatives
    settings = with_fake_tavily(searching, fake_web, search_hits(first_three) + hits)
    initial = _proposal_model(first_three)
    expanded = [
        {
            "name": f"Candidate {i}",
            "website": f"https://candidate-{i}.example/",
            "pricing_url": f"https://candidate-{i}.example/pricing",
            "what_it_does": "AI customer support for small businesses",
            "tags": SUPPORT_SMB_CONVERSATION,
        }
        for i in range(1, 10)
    ]
    expansion = tool_turns(
        [("search_web", {"query": "more AI support agent competitors"})],
        [("propose_competitors", {"product_tags": SUPPORT_SMB_CONVERSATION, "competitors": expanded})],
    )

    def script(body: dict) -> dict:
        if "Find 8 to 10 additional competitors" in str(body.get("messages", [])):
            return expansion(body)
        return initial(body)

    fake_llm.script = script
    with TestClient(create_app(settings)) as client:
        proposed = propose(client)
        response = client.post(f"/api/runs/{proposed['id']}/competitors/search")
        repeated = client.post(f"/api/runs/{proposed['id']}/competitors/search")

    assert response.status_code == 200, response.text
    proposal = response.json()["proposal"]
    assert proposal["search_expansion_status"] == "done"
    assert proposal["search_expansion_added"] == 9
    assert [c["name"] for c in proposal["alternatives"][-9:]] == [f"Candidate {i}" for i in range(1, 10)]
    assert repeated.status_code == 409
    [(_, _, first), (_, _, expansion_query)] = fake_web.calls_to("/search")
    assert json.loads(first)["max_results"] == 5
    assert json.loads(expansion_query)["max_results"] == 10


def test_the_proposal_says_when_it_was_ready_so_the_page_can_show_how_long_finding_competitors_took(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = _proposal_model([TIDIO])
    with TestClient(create_app(searching)) as client:
        run = propose(client)

    ready = datetime.fromisoformat(run["proposal"]["proposed_at"])
    assert ready >= datetime.fromisoformat(run["started_at"])


def test_the_model_sees_our_tools_directly_not_behind_hermes_tool_search(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    # Found on the first real run (2026-11-29): Hermes hid our tools behind tool_search / tool_call, and the
    # model had to pass every call as a JSON string, which it got wrong, so no competitor was proposed.
    fake_llm.script = _proposal_model([TIDIO])
    with TestClient(create_app(searching)) as client:
        propose(client)

    offered = {t["function"]["name"] for t in fake_llm.requests[0].get("tools", [])}
    assert {"search_web", "propose_competitors"} <= offered
    assert "search_knowledge_base" not in offered, "the knowledge base was removed (2026-12-14)"
    assert not offered & {"tool_search", "tool_describe", "tool_call"}


@pytest.fixture
def two_competitors(settings: Settings, fake_web: FakeWeb, fake_llm: FakeLLM, pages: Pages) -> Settings:
    """Fernly's pricing page is saved and the main agent records its Pro price; Tidio's page has no saved
    copy. The main agent proposes both."""
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.script = main_and_evaluator(
        record_claim_then_stop(
            company="Fernly Inc.",
            plan="Pro",
            kind="price",
            value_text="$49 per seat / month",
            quote=PRICING_QUOTE,
        ),
        proposal=_proposal_model([FERNLY, TIDIO]),
    )
    return with_fake_tavily(settings, fake_web, search_hits([FERNLY, TIDIO]))


def _as_proposed(run: dict) -> list[dict]:
    return [{"name": c["name"], "pricing_url": c["pricing_url"]} for c in run["proposal"]["competitors"]]


def test_no_price_search_starts_before_the_founder_confirms(
    two_competitors: Settings, fake_llm: FakeLLM, fake_nli: FakeNLI
) -> None:
    with TestClient(create_app(two_competitors)) as client:
        run = propose(client)
        time.sleep(1)  # give a wrongly started search time to show
        again = client.get(f"/api/runs/{run['id']}").json()

    assert again["status"] == "awaiting_confirmation"
    assert again["claims"] == []
    assert not any(PRICING_QUOTE in str(r["messages"]) for r in fake_llm.requests), "no pricing page was read"
    assert fake_nli.requests == []


def test_confirming_in_one_click_searches_the_proposed_competitors_and_counts_one_direction_question(
    two_competitors: Settings,
) -> None:
    with TestClient(create_app(two_competitors)) as client:
        proposed = propose(client)
        assert proposed["records"]["direction_questions"] == 1
        run = confirm(client, proposed["id"], _as_proposed(proposed))

    assert run["status"] == "done", run
    assert [c["name"] for c in run["competitors"]] == ["Tidio", "Fernly"]  # Tidio shares three tags
    by_company = {c["company"]: c for c in run["claims"]}
    assert by_company.keys() == {"Fernly", "Tidio"}  # the confirmed names, not the model's "Fernly Inc."
    assert by_company["Fernly"]["label"] == "verified"
    assert "company_id" not in by_company["Fernly"]
    assert by_company["Tidio"]["label"] == "unknown"
    assert by_company["Tidio"]["reason"] == "Page could not be read: no saved copy of it"
    assert run["records"]["direction_questions"] == 1
    [question] = run["direction_questions"]
    assert question["kind"] == "competitors"
    assert question["answer"] == ["Tidio", "Fernly"]
    assert question["changed_search"] is False


def test_the_founder_can_remove_add_and_replace_competitors_before_the_search(
    two_competitors: Settings, pages: Pages
) -> None:
    # The scripted model records the same quote on every page, so Helpwave's page states it too.
    pages.add("https://helpwave.example/pricing", f"<p>{PRICING_QUOTE}</p>")
    with TestClient(create_app(two_competitors)) as client:
        proposed = propose(client)
        _tidio, fernly = _as_proposed(proposed)
        # Tidio removed; Helpwave added in its place; Fernly kept.
        edited = [{"name": "Helpwave", "pricing_url": "https://helpwave.example/pricing"}, fernly]
        run = confirm(client, proposed["id"], edited)

    assert run["status"] == "done", run
    assert [(c["name"], c["origin"]) for c in run["competitors"]] == [
        ("Helpwave", "founder"),
        ("Fernly", "web search"),
    ]
    assert {c["company"] for c in run["claims"]} == {"Helpwave", "Fernly"}
    assert run["records"]["direction_questions"] == 1
    assert run["direction_questions"][0]["changed_search"] is True


def test_a_competitor_list_is_confirmed_once_by_its_owner_with_one_to_three_competitors(
    two_competitors: Settings,
) -> None:
    app = create_app(two_competitors)
    with TestClient(app) as client, TestClient(app) as stranger:
        proposed = propose(client)
        path = f"/api/runs/{proposed['id']}/competitors"
        one = {"name": "Fernly", "pricing_url": PRICING_URL}

        assert client.post(path, json={"competitors": []}).status_code == 422
        too_many = client.post(path, json={"competitors": [one] * 4})
        assert too_many.status_code == 422
        assert "at most 3" in too_many.json()["detail"][0]["msg"]
        assert client.post(path, json={"competitors": [{**one, "pricing_url": "fernly"}]}).status_code == 422
        assert stranger.post(path, json={"competitors": [one]}).status_code == 404
        assert client.post(path, json={"competitors": [one]}).status_code == 200
        assert client.post(path, json={"competitors": [one]}).status_code == 409
        wait_for(lambda: client.get(f"/api/runs/{proposed['id']}").json()["status"] != "running")


def test_when_no_competitor_can_be_proposed_the_founder_adds_them_and_the_search_goes_on(
    searching: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.fail_status = 429  # the only LLM provider is out of quota while proposing
    with TestClient(create_app(searching)) as client:
        proposed = propose(client)
        assert proposed["status"] == "awaiting_confirmation"
        assert proposed["proposal"]["competitors"] == []
        assert (
            proposed["proposal"]["note"]
            == "We couldn't find any close competitors. Add the ones you'd like to compare below."
        )
        fake_llm.fail_status = None
        fake_llm.script = main_and_evaluator(
            record_claim_then_stop(
                company="Fernly",
                plan="Pro",
                kind="price",
                value_text="$49 per seat / month",
                quote=PRICING_QUOTE,
            )
        )
        run = confirm(client, proposed["id"], [{"name": "Fernly", "pricing_url": PRICING_URL}])

    assert run["status"] == "done", run
    assert [c["label"] for c in run["claims"]] == ["verified"]
    assert run["direction_questions"][0]["changed_search"] is True


def test_a_competitor_reached_after_a_run_limit_is_unknown_with_that_limit_and_its_page_is_not_read(
    two_competitors: Settings, pages: Pages
) -> None:
    # Proposing uses 2 tool calls, recording Fernly's price the 3rd; handing it on is refused.
    limited = replace(two_competitors, run_limits=RunLimits(max_tool_calls=3), max_competitor_workers=1)
    with TestClient(create_app(limited)) as client:
        proposed = propose(client)
        _tidio, fernly = _as_proposed(proposed)
        run = confirm(
            client, proposed["id"], [fernly, {"name": "Helpwave", "pricing_url": "https://h.example/p"}]
        )

    assert run["records"]["limit_reached"] == "Tool call limit reached"
    assert run["records"]["tool_calls"] == 3
    by_company = {c["company"]: c for c in run["claims"]}
    assert by_company["Fernly"]["reason"] == "Tool call limit reached"
    assert by_company["Helpwave"]["label"] == "unknown"
    assert by_company["Helpwave"]["reason"] == "Tool call limit reached"  # not "no saved copy": never fetched


@pytest.fixture
def stuck() -> Iterator[threading.Event]:
    """Evaluator replies that never come in time: a script waits on this until the test ends."""
    release = threading.Event()
    yield release
    release.set()


def test_each_competitor_gets_its_share_of_the_tool_calls_so_the_first_cannot_use_them_all(
    two_competitors: Settings, fake_llm: FakeLLM, pages: Pages, stuck: threading.Event
) -> None:
    """A real run (2026-12-04) spent 75 of its 100 tool calls on Intercom's 25 claims, and the next
    competitors were cut off. Each competitor now gets a fixed equal share of what is left."""
    pages.add("https://helpwave.example/pricing", f"<p>{PRICING_QUOTE}</p>")

    def main(body: dict) -> dict:  # never stops recording: one claim (record_claim + spawn) per turn
        n = sum(1 for m in body["messages"] if m.get("role") == "tool")
        claim = {"company": "x", "plan": f"Plan {n}", "kind": "price", "value_text": "$49", "quote": "$49"}
        return {"tool_calls": [tool_call("record_claim", claim)]}

    def evaluator(body: dict) -> dict:
        stuck.wait(60)  # still busy, so only the main agents' calls count
        return {"content": "Too late."}

    proposal = _proposal_model([FERNLY, TIDIO])
    fake_llm.script = main_and_evaluator(main, evaluator, proposal=proposal)
    # Proposing uses 2 tool calls; the 8 left are 4 for each competitor: 2 claims each.
    # One worker makes the exact stop reasons deterministic; fixed sharing is the same with parallel workers.
    limited = replace(two_competitors, run_limits=RunLimits(max_tool_calls=10), max_competitor_workers=1)
    with TestClient(create_app(limited)) as client:
        proposed = propose(client)
        _tidio, fernly = _as_proposed(proposed)
        helpwave = {"name": "Helpwave", "pricing_url": "https://helpwave.example/pricing"}
        run = confirm(client, proposed["id"], [fernly, helpwave])

    by_company: dict[str, list[dict]] = {}
    for claim in run["claims"]:
        by_company.setdefault(claim["company"], []).append(claim)
    assert [c["plan"] for c in by_company["Fernly"]] == ["Plan 0", "Plan 1"]
    assert [c["plan"] for c in by_company["Helpwave"]] == ["Plan 0", "Plan 1"]
    share_used = "This competitor's share of the tool calls was used up"
    assert {c["reason"] for c in by_company["Fernly"]} == {share_used}
    assert {c["reason"] for c in by_company["Helpwave"]} == {"Tool call limit reached"}
    assert run["records"]["tool_calls"] == 10


def test_only_companies_whose_site_web_search_returned_are_proposed(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    hit = {
        "title": "Replydesk: AI agent for SaaS support",
        "url": "https://www.replydesk.example/",
        "content": "x",
    }
    searched = with_fake_tavily(settings, fake_web, [hit])
    replydesk = {
        "name": "Replydesk",
        "website": "https://replydesk.example/",
        "pricing_url": "https://replydesk.example/pricing",
        "what_it_does": "AI agent that answers SaaS support tickets",
        "tags": ["does:customer support", "customer:small businesses", "pricing_unit:resolution"],
    }
    # Named by the model with tags that match better, but web search never returned their sites.
    made_up = {"name": "Ghostco", "website": "https://ghostco.example", "tags": SUPPORT_SMB_CONVERSATION}
    fake_llm.script = web_proposal(
        SUPPORT_SMB_CONVERSATION, [made_up, TIDIO, replydesk], "AI support agent SaaS"
    )
    with TestClient(create_app(searched)) as client:
        run = propose(client)

    [(_, _, query)] = fake_web.calls_to("/search")
    assert json.loads(query)["query"] == "AI support agent SaaS"
    competitors = run["proposal"]["competitors"]
    assert [c["name"] for c in competitors] == ["Replydesk"], "a company web search never returned is dropped"
    [found] = competitors
    assert found["origin"] == "web search"
    assert "kb_id" not in found
    assert found["pricing_url"] == "https://replydesk.example/pricing"
    assert _tags(found["overlap"]) == ["does:customer support", "customer:small businesses"]
    assert run["proposal"]["note"] is None


def test_a_company_must_do_what_the_product_does_sharing_only_customers_or_pricing_unit_is_not_enough() -> (
    None
):
    """Seen live (#46): a note-taking app for students, read as priced per seat, got three support and
    meeting-notes companies because they also charge per seat."""
    quillnote = web_company("Quillnote", ["does:meeting notes", "customer:students", "pricing_unit:seat"])
    cardly = web_company("Cardly", ["does:flashcards", "customer:teams", "pricing_unit:credit"])
    seat_only = web_company("Seatco", ["does:customer support", "pricing_unit:seat"])

    ranked = rank(
        [("does", "flashcards"), ("customer", "students"), ("pricing_unit", "seat")],
        [seat_only, quillnote, cardly],
        {"seatco.example", "quillnote.example", "cardly.example"},
    )

    assert [c.name for c in ranked] == ["Cardly"]


def test_more_shared_tags_rank_first_and_ties_keep_the_models_order() -> None:
    named = [
        web_company("Zendesk", ["does:customer support"]),
        web_company("Druid AI", ["does:agent platform", "does:customer support"]),
        web_company("Tidio", ["does:customer support", "customer:small businesses"]),
    ]

    ranked = rank(
        [("does", "customer support"), ("customer", "small businesses")],
        named,
        {"zendesk.example", "druid-ai.example", "tidio.example"},
    )

    assert [c.name for c in ranked] == ["Tidio", "Zendesk", "Druid AI"]


def test_a_company_web_search_found_on_its_pricing_page_counts_once_whatever_the_model_repeats() -> None:
    by_pricing_page = {  # web search returned its pricing page, not its site
        "name": "Fernly",
        "website": "https://fernly.io",
        "pricing_url": "https://www.fernly.example/pricing",
        "tags": ["does:customer support"],
    }
    again = {**by_pricing_page, "name": "Fernly Inc."}

    ranked = rank([("does", "customer support")], [by_pricing_page, again], {"fernly.example"})

    assert [(c.name, c.origin) for c in ranked] == [("Fernly", "web search")]


def test_expansion_ranking_excludes_the_existing_pool_and_caps_new_candidates_at_ten() -> None:
    companies = [web_company(f"Support {i}", ["does:customer support"]) for i in range(12)]

    ranked = rank(
        [("does", "customer support")],
        companies,
        {f"support-{i}.example" for i in range(12)},
        limit=10,
        excluded_hosts={"support-0.example"},
        excluded_names={"SUPPORT 1"},
    )

    assert [c.name for c in ranked] == [f"Support {i}" for i in range(2, 12)]


def test_web_finds_that_do_what_the_product_does_are_proposed_without_a_warning(
    settings: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    studyfox = web_company(
        "Studyfox",
        ["does:flashcards", "customer:students", "pricing_unit:subscription"],
        what="AI flashcards from your notes",
    )
    quillnote = web_company("Quillnote", ["does:meeting notes", "customer:students", "pricing_unit:seat"])
    searched = with_fake_tavily(settings, fake_web, search_hits([studyfox, quillnote]))
    product = ["does:flashcards", "customer:students", "pricing_unit:seat"]
    # Quillnote shares only the customer type and pricing unit: never proposed.
    fake_llm.script = web_proposal(product, [quillnote, studyfox], "AI flashcards app")
    with TestClient(create_app(searched)) as client:
        run = propose(client, "A note-taking app for students with AI flashcards")

    proposal = run["proposal"]
    assert [c["name"] for c in proposal["competitors"]] == ["Studyfox"]
    assert proposal["competitors"][0]["origin"] == "web search"
    assert proposal["note"] is None


def test_the_model_is_told_to_tag_candidates_with_the_products_words_and_not_given_a_directory(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    """Only a "does" value spelled the same way matches (#46 review), so the model is told to reuse the
    product's words for its candidates. There is no company directory to reuse values from any more."""
    fake_llm.script = _proposal_model([TIDIO, DESKLY], product_tags=["does:customer support"])
    with TestClient(create_app(searching)) as client:
        run = propose(client, "An AI support agent that answers customer tickets")

    told = json.dumps(fake_llm.requests[0]["messages"])
    assert "same words as the product" in told
    assert "knowledge base" not in told.lower()
    assert [c["name"] for c in run["proposal"]["competitors"]] == ["Tidio", "Deskly"]


def test_a_product_that_is_not_an_ai_agent_is_told_plainly_it_is_outside_the_agents_scope(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    """The owner's decision (2026-12-08, after #46): for a bakery the agent does not hunt for competitors; it
    says the product is outside what it covers. Any candidate it names anyway is dropped."""
    fake_llm.script = tool_turns(
        [("search_web", {"query": "sourdough subscription"})],
        [
            (
                "propose_competitors",
                {
                    "ai_agent": False,
                    "product_tags": ["does:sourdough bread subscriptions"],
                    "competitors": [TIDIO],
                },
            )
        ],
    )
    with TestClient(create_app(searching)) as client:
        run = propose(
            client, "A bakery in Lyon selling sourdough bread subscriptions, priced per monthly box"
        )

    told = json.dumps(fake_llm.requests[0]["messages"])
    assert "only when the product is clearly not an AI agent product" in told
    assert "when in doubt, true" in told
    assert "ai_agent" in json.dumps(fake_llm.requests[0]["tools"])
    proposal = run["proposal"]
    assert proposal["outside_scope"] is True
    assert proposal["competitors"] == []
    assert proposal["note"] == (
        "This is outside what I cover: I compare the prices of AI agent products, and yours does not look "
        "like one. If an AI does the work in your product, say so in your description and start a new run."
    )


def test_an_ai_agent_product_marked_in_scope_gets_its_candidates_and_no_note(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = tool_turns(
        [("search_web", {"query": "AI support agent"})],
        [
            (
                "propose_competitors",
                {
                    "ai_agent": True,
                    "product_tags": SUPPORT_SMB_CONVERSATION,
                    "competitors": [TIDIO, FERNLY],
                },
            )
        ],
    )
    with TestClient(create_app(searching)) as client:
        run = propose(client)

    proposal = run["proposal"]
    assert [c["name"] for c in proposal["competitors"]] == ["Tidio", "Fernly"]
    assert proposal["note"] is None
    assert proposal["outside_scope"] is False


def test_a_product_read_with_no_does_tag_gets_the_plain_no_match_message(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = _proposal_model([TIDIO], product_tags=["customer:small businesses"])
    with TestClient(create_app(searching)) as client:
        run = propose(client, "Something for small businesses")

    proposal = run["proposal"]
    assert proposal["competitors"] == []
    assert proposal["note"] == (
        "Web search found no company like yours. Add the competitors you want compared."
    )


def test_when_no_company_web_search_found_does_what_the_product_does_the_page_says_so(
    searching: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = _proposal_model([QUILLNOTE, RINGO], product_tags=["does:flashcards"])
    with TestClient(create_app(searching)) as client:
        run = propose(client, "AI flashcards for students")

    proposal = run["proposal"]
    assert proposal["competitors"] == []
    assert proposal["note"] == (
        "Web search found no company like yours. Add the competitors you want compared."
    )


def test_a_database_from_before_the_knowledge_base_was_removed_loses_its_tables_and_columns(
    database_url: str,
) -> None:
    db = Database(database_url)
    db.init_schema()
    with db.connect() as conn:  # what a database made before 2026-12-14 still holds
        conn.execute("CREATE TABLE kb_companies (id TEXT PRIMARY KEY)")
        conn.execute("ALTER TABLE claims ADD COLUMN company_id TEXT")
        conn.execute("ALTER TABLE run_competitors ADD COLUMN kb_id TEXT")

    db.init_schema()

    with db.connect() as conn:
        rows = conn.execute("SELECT table_name, column_name FROM information_schema.columns").fetchall()
    tables = {r["table_name"] for r in rows}
    columns = {(r["table_name"], r["column_name"]) for r in rows}
    assert not {t for t in tables if t.startswith("kb_")}
    assert ("claims", "company_id") not in columns
    assert ("run_competitors", "kb_id") not in columns
