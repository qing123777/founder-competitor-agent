"""Knowledge base: rebuilt from the seed file, browsed on the directory API, read (not written) by agents."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from pricing_agent.app import create_app
from pricing_agent.db import Database
from pricing_agent.knowledge import MAX_AGENT_RESULTS, KnowledgeBase, search_tool
from pricing_agent.settings import Settings
from tests.conftest import KNOWLEDGE_SEED, FakeLLM, Pages, kb_company, wait_for, write_seed

READ = "2026-11-20"


def _fact(field: str, value: str, source: str = "https://fernly.example/pricing") -> dict:
    return {"field": field, "value": value, "source_url": source, "source_date": READ, "quote": value}


def _tag(kind: str, value: str, source: str = "https://fernly.example/pricing") -> dict:
    return {"kind": kind, "value": value, "source_url": source, "source_date": READ, "quote": value}


SEED = {
    "datasets": [{"name": "Example dataset", "licence": "MIT", "url": "https://example.org/ds"}],
    "companies": [
        {
            "id": "fernly",
            "name": "Fernly",
            "facts": [
                _fact("what_it_does", "AI support agent that answers customer tickets"),
                _fact("pricing_page", "https://fernly.example/pricing"),
                _fact("pricing_unit", "per seat"),
            ],
            "tags": [_tag("does", "customer support"), _tag("customer", "SMB"), _tag("pricing_unit", "seat")],
        },
        {
            "id": "tallowbot",
            "name": "Tallowbot",
            "facts": [
                _fact(
                    "what_it_does", "Voice agent that answers phone calls", "https://tallowbot.example/about"
                ),
                _fact("about_page", "https://tallowbot.example/about", "https://tallowbot.example/about"),
            ],
            "tags": [
                _tag("does", "voice agent", "https://tallowbot.example/about"),
                _tag("customer", "SMB", "https://tallowbot.example/about"),
                _tag("pricing_unit", "minute", "https://tallowbot.example/pricing"),
            ],
        },
    ],
}


@pytest.fixture
def seeded(settings: Settings, tmp_path: Path) -> Settings:
    seed = tmp_path / "seed.json"
    seed.write_text(json.dumps(SEED))
    return replace(settings, knowledge_seed=seed)


def _names(body: dict) -> list[str]:
    return [c["name"] for c in body["companies"]]


def test_the_directory_lists_every_company_with_each_fact_s_source_and_date(seeded: Settings) -> None:
    with TestClient(create_app(seeded)) as client:
        body = client.get("/api/companies").json()

    assert _names(body) == ["Fernly", "Tallowbot"]
    fernly = body["companies"][0]
    does = next(f for f in fernly["facts"] if f["field"] == "what_it_does")
    assert does == {
        "field": "what_it_does",
        "value": "AI support agent that answers customer tickets",
        "source_url": "https://fernly.example/pricing",
        "source_date": READ,
    }
    assert {
        "kind": "customer",
        "value": "SMB",
        "source_url": "https://fernly.example/pricing",
        "source_date": READ,
    } in (fernly["tags"])
    assert {"kind": "does", "value": "voice agent"} in body["tags"]


def test_the_directory_filters_by_search_text_and_by_tags(seeded: Settings) -> None:
    with TestClient(create_app(seeded)) as client:
        by_text = client.get("/api/companies", params={"q": "PHONE"}).json()
        by_tag = client.get("/api/companies", params={"tag": "customer:SMB"}).json()
        by_tags = client.get("/api/companies", params={"tag": ["customer:SMB", "pricing_unit:seat"]}).json()
        none = client.get("/api/companies", params={"q": "support", "tag": "does:voice agent"}).json()

    assert _names(by_text) == ["Tallowbot"]
    assert _names(by_tag) == ["Fernly", "Tallowbot"]
    assert _names(by_tags) == ["Fernly"]
    assert _names(none) == []
    assert none["tags"], "the filters still list every tag"


def test_a_search_matches_words_not_the_whole_phrase(seeded: Settings) -> None:
    """The main agent searches with a description, such as "AI customer support agent for B2B SaaS": no
    company states that phrase, but Fernly matches its words (bug #31)."""
    with TestClient(create_app(seeded)) as client:
        phrase = client.get("/api/companies", params={"q": "AI customer support agent for B2B SaaS"}).json()
        plural = client.get("/api/companies", params={"q": "phone calls agents"}).json()

    assert _names(phrase) == ["Fernly"]
    assert _names(plural) == ["Tallowbot"]


def test_companies_matching_more_words_come_first(seeded: Settings) -> None:
    with TestClient(create_app(seeded)) as client:
        body = client.get("/api/companies", params={"q": "support for phone calls"}).json()

    # Tallowbot matches "phone" and "calls", Fernly only "support".
    assert _names(body) == ["Tallowbot", "Fernly"]


def test_words_every_company_shares_are_ignored_unless_they_are_all_there_is(seeded: Settings) -> None:
    """ "AI" and "agent" fit every company here, so alone they would match everything and rank nothing."""
    with TestClient(create_app(seeded)) as client:
        common = client.get("/api/companies", params={"q": "AI agent"}).json()
        voice = client.get("/api/companies", params={"q": "AI voice agent"}).json()

    assert _names(common) == ["Fernly", "Tallowbot"]
    assert _names(voice) == ["Tallowbot"]


def test_a_word_in_every_company_s_web_address_matches_none(seeded: Settings) -> None:
    """Every company has its website, pricing and About page as facts: "pricing" or "example" in a search
    must not match them all."""
    with TestClient(create_app(seeded)) as client:
        body = client.get("/api/companies", params={"q": "voice pricing example"}).json()

    assert _names(body) == ["Tallowbot"]


def test_accented_and_one_letter_words_do_not_match_everything(seeded: Settings) -> None:
    with TestClient(create_app(seeded)) as client:
        accented = client.get("/api/companies", params={"q": "téléphone voice"}).json()
        letter = client.get("/api/companies", params={"q": "r voice"}).json()

    assert _names(accented) == ["Tallowbot"]
    assert _names(letter) == ["Tallowbot"]


def test_the_real_seed_answers_a_customer_support_search(settings: Settings) -> None:
    """Bug #31 on the shipped seed: a customer-support description finds support companies."""
    with TestClient(create_app(replace(settings, knowledge_seed=KNOWLEDGE_SEED))) as client:
        support = client.get("/api/companies", params={"q": "AI customer support agent for B2B SaaS"}).json()
        helpdesk = client.get("/api/companies", params={"q": "helpdesk ticketing AI"}).json()

    assert {"Zendesk", "Intercom", "Tidio"} <= set(_names(support))
    assert {"Zendesk", "Freshdesk", "Intercom"} <= set(_names(helpdesk))


def test_the_agents_get_only_the_best_matching_companies(settings: Settings, tmp_path: Path) -> None:
    """Every fact of every company costs model tokens: a broad search gives the agents the best few only."""
    many = [kb_company(f"desk{i:02}", f"Desk {i:02}", ["does:customer support"]) for i in range(12)]
    best = kb_company("ringo", "Ringo", ["does:customer support", "customer:agency"])
    seed = write_seed(tmp_path, [*many, best])
    with TestClient(create_app(replace(settings, knowledge_seed=seed))):
        found = json.loads(search_tool({"query": "customer support for agencies"}))["companies"]

    assert len(found) == MAX_AGENT_RESULTS < 13
    assert found[0]["name"] == "Ringo"  # "agencies" finds "agency"


def test_the_seed_file_rebuilds_the_knowledge_base_from_scratch(seeded: Settings, tmp_path: Path) -> None:
    with TestClient(create_app(seeded)):
        pass
    smaller = tmp_path / "smaller.json"
    smaller.write_text(json.dumps({**SEED, "companies": SEED["companies"][1:]}))

    with TestClient(create_app(replace(seeded, knowledge_seed=smaller))) as client:
        body = client.get("/api/companies").json()
    assert _names(body) == ["Tallowbot"]
    assert {"kind": "customer", "value": "SMB"} in body["tags"]
    assert {"kind": "pricing_unit", "value": "seat"} not in body["tags"]


def test_a_seed_file_with_a_price_is_refused(seeded: Settings, tmp_path: Path) -> None:
    bad = json.loads(json.dumps(SEED))
    bad["companies"][0]["facts"].append(_fact("pricing_unit", "$49 per seat"))
    seed = tmp_path / "bad.json"
    seed.write_text(json.dumps(bad))

    with pytest.raises(ValueError, match="Prices are never stored"):
        with TestClient(create_app(replace(seeded, knowledge_seed=seed))):
            pass


def test_the_knowledge_base_refuses_writes_from_its_readers(seeded: Settings) -> None:
    with TestClient(create_app(seeded)):
        pass
    kb = KnowledgeBase(Database(seeded.database_url))
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        with kb.connect() as conn:
            conn.execute("DELETE FROM kb_companies")
    assert [c["name"] for c in kb.search()] == ["Fernly", "Tallowbot"]


def test_the_main_agent_reads_the_knowledge_base_during_a_run(
    seeded: Settings, fake_llm: FakeLLM, pages: Pages
) -> None:
    pages.add("https://fernly.example/pricing", "<p>Pricing</p>")

    def script(body: dict) -> dict:
        if any(m.get("role") == "tool" for m in body.get("messages", [])):
            return {"content": "Done."}
        args = json.dumps({"query": "support", "tags": ["customer:SMB"]})
        call = {
            "id": "kb_1",
            "type": "function",
            "function": {"name": "search_knowledge_base", "arguments": args},
        }
        return {"tool_calls": [call]}

    fake_llm.script = script
    with TestClient(create_app(seeded)) as client:
        res = client.post(
            "/api/runs",
            json={
                "product_description": "AI support agent",
                "competitor_url": "https://fernly.example/pricing",
            },
        )
        run_id = res.json()["id"]
        wait_for(lambda: client.get(f"/api/runs/{run_id}").json()["status"] != "running")
        run = client.get(f"/api/runs/{run_id}").json()
        after = client.get("/api/companies").json()

    assert run["status"] == "done", run
    [tool_reply] = [m for m in fake_llm.requests[-1]["messages"] if m.get("role") == "tool"]
    found = json.loads(tool_reply["content"])["companies"]
    assert [c["name"] for c in found] == ["Fernly"]
    assert {"field": "pricing_unit", "value": "per seat", "source_url": "https://fernly.example/pricing",
            "source_date": READ} in found[0]["facts"]  # fmt: skip
    assert _names(after) == ["Fernly", "Tallowbot"]
