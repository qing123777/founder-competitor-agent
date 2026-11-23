"""Seed pipeline: dataset rows with drafted facts in, only checked facts out, each with source and date."""

from __future__ import annotations

from datetime import date

import pytest

from pricing_agent.knowledge_seed import build_seed
from pricing_agent.providers import SavedPageFetcher
from tests.conftest import Pages

TODAY = date(2026, 11, 22)
PRICING = "https://fernly.example/pricing"


@pytest.fixture
def fetcher(pages: Pages) -> SavedPageFetcher:
    """Fernly's saved pricing page; any other URL cannot be read."""
    pages.add(
        PRICING,
        "<html><body><h1>Fernly pricing</h1><p>Fernly is an AI support agent for small teams.</p>"
        "<p>Pro: $49 per seat / month</p></body></html>",
    )
    return SavedPageFetcher(pages.root)


def _draft(**over: object) -> dict:
    row = {
        "id": "fernly",
        "name": "Fernly",
        "dataset": {"name": "DeepNLP/ai-agent-directory", "row": "fernly"},
        "facts": [
            {
                "field": "what_it_does",
                "value": "AI support agent for small teams",
                "source_url": PRICING,
                "quote": "Fernly is an AI support agent for small teams.",
            },
            {"field": "pricing_page", "value": PRICING, "source_url": PRICING},
            {
                "field": "pricing_unit",
                "value": "per seat",
                "source_url": PRICING,
                "quote": "per seat / month",
            },
        ],
        "tags": [
            {"kind": "customer", "value": "small teams", "source_url": PRICING, "quote": "for small teams"}
        ],
    }
    row.update(over)
    return row


def test_facts_whose_quote_is_on_the_page_are_kept_with_the_date_the_page_was_read(
    fetcher: SavedPageFetcher,
) -> None:
    seed, rejected = build_seed([_draft()], fetcher, today=TODAY)

    [company] = seed["companies"]
    assert company["id"] == "fernly"
    assert [f["field"] for f in company["facts"]] == ["what_it_does", "pricing_page", "pricing_unit"]
    assert all(f["source_date"] == "2026-11-22" for f in [*company["facts"], *company["tags"]])
    assert company["dataset"] == {"name": "DeepNLP/ai-agent-directory", "row": "fernly"}
    assert rejected == []


def test_a_fact_whose_quote_is_not_on_the_page_is_rejected_with_the_reason(fetcher: SavedPageFetcher) -> None:
    draft = _draft(
        facts=[
            {"field": "pricing_unit", "value": "per minute", "source_url": PRICING, "quote": "per minute"}
        ],
        tags=[],
    )
    seed, rejected = build_seed([draft], fetcher, today=TODAY)

    assert seed["companies"] == []
    assert rejected == [
        {
            "company": "fernly",
            "item": "pricing_unit: per minute",
            "reason": "Quote not found on the saved page",
        }
    ]


def test_a_price_is_never_imported_even_when_its_quote_is_on_the_page(fetcher: SavedPageFetcher) -> None:
    price = {"field": "pricing_unit", "value": "$49 per seat", "source_url": PRICING, "quote": "$49 per seat"}
    seed, rejected = build_seed([_draft(facts=[price])], fetcher, today=TODAY)

    assert all("$" not in f["value"] for c in seed["companies"] for f in c["facts"])
    assert [r["reason"] for r in rejected] == ["Prices are never stored in the knowledge base"]


def test_facts_from_a_page_that_cannot_be_read_are_rejected(fetcher: SavedPageFetcher) -> None:
    about = "https://fernly.example/about"
    gone = {"field": "about_page", "value": about, "source_url": about}
    _, rejected = build_seed([_draft(facts=[gone], tags=[])], fetcher, today=TODAY)

    assert rejected == [
        {"company": "fernly", "item": f"about_page: {about}", "reason": "Page could not be read"}
    ]


def test_an_extra_check_such_as_the_evaluator_agent_can_reject_a_fact(fetcher: SavedPageFetcher) -> None:
    def evaluator(item: dict, _page: str) -> str | None:
        return "Source does not support the claim" if item.get("kind") == "customer" else None

    seed, rejected = build_seed([_draft()], fetcher, today=TODAY, checks=[evaluator])

    assert seed["companies"][0]["tags"] == []
    assert [r["reason"] for r in rejected] == ["Source does not support the claim"]
    assert seed["companies"][0]["facts"][0]["checked_by"] == ["evaluator"]
