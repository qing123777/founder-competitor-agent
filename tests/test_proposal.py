"""Run seam: the main agent proposes competitors from a description, and the founder confirms or edits them
before any price search starts."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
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
    kb_company,
    main_and_evaluator,
    propose,
    record_claim_then_stop,
    tool_call,
    tool_turns,
    wait_for,
    with_fake_tavily,
    write_seed,
)

SUPPORT_SMB_CONVERSATION = ["does:customer support", "customer:small businesses", "pricing_unit:conversation"]

KB = [
    kb_company("tidio", "Tidio", SUPPORT_SMB_CONVERSATION, what="AI customer service chatbot"),
    kb_company("deskly", "Deskly", SUPPORT_SMB_CONVERSATION),
    kb_company(
        "fernly", "Fernly", ["does:customer support", "customer:small businesses", "pricing_unit:seat"]
    ),
    kb_company("helpwave", "Helpwave", ["does:customer support", "customer:enterprise", "pricing_unit:seat"]),
    kb_company(
        "tallowbot", "Tallowbot", ["does:voice agent", "customer:small businesses", "pricing_unit:minute"]
    ),
    kb_company("chatty", "Chatty", ["does:customer support", "customer:agencies", "pricing_unit:credit"]),
    kb_company("ringo", "Ringo", ["does:voice agent", "customer:agencies", "pricing_unit:conversation"]),
    kb_company("quillnote", "Quillnote", ["does:meeting notes", "customer:teams", "pricing_unit:seat"]),
]


@pytest.fixture
def seeded(settings: Settings, tmp_path: Path) -> Settings:
    return replace(settings, knowledge_seed=write_seed(tmp_path, KB))


def _proposal_model(competitors: list[dict], product_tags: list[str] = SUPPORT_SMB_CONVERSATION):
    """The main agent reads the knowledge base, then proposes."""
    return tool_turns(
        [("search_knowledge_base", {"query": "support"})],
        [("propose_competitors", {"product_tags": product_tags, "competitors": competitors})],
    )


def _tags(items: list[dict]) -> list[str]:
    return [f"{t['kind']}:{t['value']}" for t in items]


def test_a_description_yields_three_initial_proposals_and_keeps_more_ranked_candidates_to_expand(
    seeded: Settings, fake_llm: FakeLLM
) -> None:
    # The model names four companies; code ranks every matching knowledge base company. The three best are
    # shown first, while the remaining ranked candidates are kept for a no-search "show more" action.
    fake_llm.script = _proposal_model([{"kb_id": i} for i in ("deskly", "tidio", "fernly", "ringo")])
    with TestClient(create_app(seeded)) as client:
        run = propose(client, "An AI support agent for small SaaS businesses, priced per conversation")

    assert run["status"] == "awaiting_confirmation", run
    proposal = run["proposal"]
    assert _tags(proposal["product_tags"]) == SUPPORT_SMB_CONVERSATION
    names = [c["name"] for c in proposal["competitors"]]
    assert names == ["Deskly", "Tidio", "Fernly"]
    assert [c["name"] for c in proposal["alternatives"]] == ["Chatty", "Helpwave"]
    tidio = proposal["competitors"][1]
    assert tidio["origin"] == "knowledge base"
    assert tidio["pricing_url"] == "https://tidio.example/pricing"
    assert tidio["what_it_does"] == "AI customer service chatbot"
    assert _tags(tidio["overlap"]) == SUPPORT_SMB_CONVERSATION
    fernly = proposal["competitors"][2]
    assert _tags(fernly["overlap"]) == ["does:customer support", "customer:small businesses"]
    assert proposal["note"] is None, "directory companies match, so nothing to warn about"
    assert run["claims"] == []
    [question] = run["direction_questions"]
    assert question["options"] == ["Deskly", "Tidio", "Fernly"]


def test_search_expansion_finds_up_to_ten_new_candidates_and_cannot_repeat(
    seeded: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    hits = [
        {
            "title": f"Candidate {i}: AI support agent",
            "url": f"https://candidate-{i}.example/",
            "content": "AI customer support for small businesses",
        }
        for i in range(1, 10)
    ]
    settings = with_fake_tavily(seeded, fake_web, hits)
    initial = _proposal_model([{"kb_id": "tidio"}])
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
    [(_, _, query)] = fake_web.calls_to("/search")
    assert json.loads(query)["max_results"] == 10


def test_the_proposal_says_when_it_was_ready_so_the_page_can_show_how_long_finding_competitors_took(
    seeded: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = _proposal_model([{"kb_id": "tidio"}])
    with TestClient(create_app(seeded)) as client:
        run = propose(client)

    ready = datetime.fromisoformat(run["proposal"]["proposed_at"])
    assert ready >= datetime.fromisoformat(run["started_at"])


def test_the_model_sees_our_tools_directly_not_behind_hermes_tool_search(
    seeded: Settings, fake_llm: FakeLLM
) -> None:
    # Found on the first real run (2026-11-29): Hermes hid our tools behind tool_search / tool_call, and the
    # model had to pass every call as a JSON string, which it got wrong, so no competitor was proposed.
    fake_llm.script = _proposal_model([{"kb_id": "tidio"}])
    with TestClient(create_app(seeded)) as client:
        propose(client)

    offered = {t["function"]["name"] for t in fake_llm.requests[0].get("tools", [])}
    assert {"search_knowledge_base", "search_web", "propose_competitors"} <= offered
    assert not offered & {"tool_search", "tool_describe", "tool_call"}


@pytest.fixture
def two_competitors(settings: Settings, tmp_path: Path, fake_llm: FakeLLM, pages: Pages) -> Settings:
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
        proposal=_proposal_model([{"kb_id": "fernly"}, {"kb_id": "tidio"}]),
    )
    fernly = kb_company("fernly", "Fernly", ["does:customer support", "customer:small businesses"])
    return replace(settings, knowledge_seed=write_seed(tmp_path, [fernly, KB[0]]))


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
    assert by_company["Fernly"]["company_id"] == "fernly"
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
        ("Fernly", "knowledge base"),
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
    seeded: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add(PRICING_URL, PRICING_HTML)
    fake_llm.fail_status = 429  # the only LLM provider is out of quota while proposing
    with TestClient(create_app(seeded)) as client:
        proposed = propose(client)
        assert proposed["status"] == "awaiting_confirmation"
        assert proposed["proposal"]["competitors"] == []
        assert (
            proposed["proposal"]["note"]
            == "No competitors could be proposed. Add the ones you want compared."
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

    proposal = _proposal_model([{"kb_id": "fernly"}, {"kb_id": "tidio"}])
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


def test_a_company_found_by_web_search_but_not_in_the_knowledge_base_can_be_proposed(
    seeded: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    hit = {
        "title": "Replydesk: AI agent for SaaS support",
        "url": "https://www.replydesk.example/",
        "content": "x",
    }
    settings = with_fake_tavily(seeded, fake_web, [hit])
    replydesk = {
        "name": "Replydesk",
        "website": "https://www.replydesk.example/",
        "pricing_url": "https://replydesk.example/pricing",
        "what_it_does": "AI agent that answers SaaS support tickets",
        "tags": ["does:customer support", "customer:small businesses", "pricing_unit:resolution"],
    }
    made_up = {"name": "Ghostco", "website": "https://ghostco.example", "tags": SUPPORT_SMB_CONVERSATION}
    fake_llm.script = tool_turns(
        [("search_knowledge_base", {"query": "support"}), ("search_web", {"query": "AI support agent SaaS"})],
        [
            (
                "propose_competitors",
                {"product_tags": SUPPORT_SMB_CONVERSATION, "competitors": [replydesk, made_up]},
            )
        ],
    )
    with TestClient(create_app(settings)) as client:
        run = propose(client)

    [(_, _, query)] = fake_web.calls_to("/search")
    assert json.loads(query)["query"] == "AI support agent SaaS"
    competitors = {c["name"]: c for c in run["proposal"]["competitors"]}
    assert "Ghostco" not in competitors, "a company web search never returned is not proposed"
    found = competitors["Replydesk"]
    assert found["origin"] == "web search"
    assert found["kb_id"] is None
    assert found["pricing_url"] == "https://replydesk.example/pricing"
    assert _tags(found["overlap"]) == ["does:customer support", "customer:small businesses"]
    # Ties go to the companies the model named, so Replydesk comes before Fernly (both share two tags).
    assert [c["name"] for c in run["proposal"]["competitors"]] == ["Deskly", "Tidio", "Replydesk"]


def test_a_company_must_do_what_the_product_does_sharing_only_customers_or_pricing_unit_is_not_enough() -> (
    None
):
    """Seen live (#46): a note-taking app for students, read as priced per seat, got three support and
    meeting-notes companies because they also charge per seat."""
    companies = [
        kb_company(
            "quillnote", "Quillnote", ["does:meeting notes", "customer:students", "pricing_unit:seat"]
        ),
        kb_company("cardly", "Cardly", ["does:flashcards", "customer:teams", "pricing_unit:credit"]),
    ]
    seat_only = {
        "name": "Seatco",
        "website": "https://seatco.example",
        "tags": ["does:customer support", "pricing_unit:seat"],
    }

    ranked = rank(
        [("does", "flashcards"), ("customer", "students"), ("pricing_unit", "seat")],
        [seat_only],
        companies,
        {"seatco.example"},
    )

    assert [c.name for c in ranked] == ["Cardly"]


def test_expansion_ranking_excludes_the_existing_pool_and_caps_new_candidates_at_ten() -> None:
    companies = [kb_company(f"support-{i}", f"Support {i}", ["does:customer support"]) for i in range(12)]

    ranked = rank(
        [("does", "customer support")],
        [],
        companies,
        set(),
        limit=10,
        excluded_kb_ids={"support-0"},
    )

    assert len(ranked) == 10
    assert "support-0" not in {candidate.kb_id for candidate in ranked}


def test_with_no_directory_company_like_the_product_only_web_finds_are_proposed_and_the_page_says_so(
    seeded: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    hit = {"title": "Studyfox: AI flashcards", "url": "https://studyfox.example/", "content": "x"}
    settings = with_fake_tavily(seeded, fake_web, [hit])
    studyfox = {
        "name": "Studyfox",
        "website": "https://studyfox.example/",
        "what_it_does": "AI flashcards from your notes",
        "tags": ["does:flashcards", "customer:students", "pricing_unit:subscription"],
    }
    product = ["does:flashcards", "customer:students", "pricing_unit:seat"]
    fake_llm.script = tool_turns(
        [("search_knowledge_base", {"query": "flashcards"}), ("search_web", {"query": "AI flashcards app"})],
        [
            (
                "propose_competitors",
                # Quillnote shares only the customer type and pricing unit: never proposed.
                {"product_tags": product, "competitors": [{"kb_id": "quillnote"}, studyfox]},
            )
        ],
    )
    with TestClient(create_app(settings)) as client:
        run = propose(client, "A note-taking app for students with AI flashcards")

    proposal = run["proposal"]
    assert [c["name"] for c in proposal["competitors"]] == ["Studyfox"]
    assert proposal["competitors"][0]["origin"] == "web search"
    assert proposal["note"] == (
        "Our company directory has no company like yours. These were found by web search only: "
        "check them before you confirm."
    )


def test_the_model_is_told_to_reuse_the_directorys_does_values_so_a_support_agent_gets_directory_companies(
    seeded: Settings, fake_llm: FakeLLM
) -> None:
    """Only a "does" value spelled as the directory spells it can match (#46 review): the model sees the
    directory's values and is told to reuse one whenever it fits."""
    fake_llm.script = _proposal_model([], product_tags=["does:customer support"])
    with TestClient(create_app(seeded)) as client:
        run = propose(client, "An AI support agent that answers customer tickets")

    told = json.dumps(fake_llm.requests[0]["messages"])
    assert "- does: customer support, meeting notes, voice agent" in told
    assert "reuse" in told
    proposal = run["proposal"]
    assert [c["origin"] for c in proposal["competitors"]] == ["knowledge base"] * 3
    assert proposal["note"] is None


def test_the_directory_match_is_judged_on_the_whole_directory_not_on_what_the_model_searched_or_named(
    seeded: Settings, fake_llm: FakeLLM, fake_web: FakeWeb
) -> None:
    hit = {"title": "Notewise", "url": "https://notewise.example/", "content": "x"}
    settings = with_fake_tavily(seeded, fake_web, [hit])
    notewise = {"name": "Notewise", "website": "https://notewise.example/", "tags": ["does:meeting notes"]}
    fake_llm.script = tool_turns(
        [("search_knowledge_base", {"query": "zzz"}), ("search_web", {"query": "meeting notes AI"})],
        [("propose_competitors", {"product_tags": ["does:meeting notes"], "competitors": [notewise]})],
    )
    with TestClient(create_app(settings)) as client:
        run = propose(client, "AI meeting notes for teams")

    proposal = run["proposal"]
    assert {c["name"] for c in proposal["competitors"]} == {"Quillnote", "Notewise"}
    assert proposal["note"] is None, "Quillnote is in the directory, though the model never named it"


def test_a_product_that_is_not_an_ai_agent_is_told_plainly_it_is_outside_the_agents_scope(
    seeded: Settings, fake_llm: FakeLLM
) -> None:
    """The owner's decision (2026-12-08, after #46): for a bakery the agent does not hunt for competitors; it
    says the product is outside what it covers. Any candidate it names anyway is dropped."""
    fake_llm.script = tool_turns(
        [
            (
                "propose_competitors",
                {
                    "ai_agent": False,
                    "product_tags": ["does:sourdough bread subscriptions"],
                    "competitors": [{"kb_id": "tidio"}],
                },
            )
        ],
    )
    with TestClient(create_app(seeded)) as client:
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
    seeded: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = tool_turns(
        [("search_knowledge_base", {"query": "support"})],
        [
            (
                "propose_competitors",
                {
                    "ai_agent": True,
                    "product_tags": SUPPORT_SMB_CONVERSATION,
                    "competitors": [{"kb_id": "tidio"}],
                },
            )
        ],
    )
    with TestClient(create_app(seeded)) as client:
        run = propose(client)

    proposal = run["proposal"]
    assert [c["name"] for c in proposal["competitors"]] == ["Tidio", "Deskly", "Fernly"]
    assert proposal["note"] is None
    assert proposal["outside_scope"] is False


def test_a_product_read_with_no_does_tag_gets_the_plain_no_match_message(
    seeded: Settings, fake_llm: FakeLLM
) -> None:
    fake_llm.script = _proposal_model([{"kb_id": "tidio"}], product_tags=["customer:small businesses"])
    with TestClient(create_app(seeded)) as client:
        run = propose(client, "Something for small businesses")

    proposal = run["proposal"]
    assert proposal["competitors"] == []
    assert proposal["note"] == (
        "Our company directory has no company like yours. Add the competitors you want compared."
    )


def test_on_a_tie_a_company_that_does_only_what_the_product_does_comes_first() -> None:
    """Many directory companies share the one "does" tag: those that also do other things (an agent
    platform, a knowledge base) come after those focused on it, whatever their names."""
    companies = [
        kb_company("druid", "Druid AI", ["does:agent platform", "does:customer support"]),
        kb_company("egain", "eGain", ["does:customer support", "does:knowledge base"]),
        kb_company("tidio", "Tidio", ["does:customer support", "customer:small businesses"]),
        kb_company("zendesk", "Zendesk", ["does:customer support"]),
    ]

    ranked = rank([("does", "customer support")], [], companies, set())

    assert [c.name for c in ranked] == ["Tidio", "Zendesk", "Druid AI", "eGain"]
