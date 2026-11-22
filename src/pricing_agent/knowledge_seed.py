"""Seed pipeline: turn dataset rows with drafted facts into the knowledge base seed file.

Each drafted fact names the official page it comes from (a pricing or About page) and, for a text fact, the
exact quote. The pipeline reads every source page once, runs each check on each fact, and keeps only facts
that pass every check, dated with the day the page was read. A company with no fact left is dropped.

The checks are a list, so the evaluator agent's support check (#4) plugs in as one more `Check` next to the
code checks here. Until it does, a fact in the seed has passed the code checks only; `checked_by` on each
fact says which checks it passed.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from typing import Any
from urllib.parse import urlparse

from pricing_agent.knowledge import FACT_FIELDS, NO_PRICES, TAG_KINDS, looks_like_price
from pricing_agent.pages import html_to_markdown, quote_on_page
from pricing_agent.providers import Fetcher, FetchError

URL_FIELDS = ("website", "pricing_page", "about_page")

Check = Callable[[dict[str, Any], str], str | None]
"""A check takes a drafted fact (or tag) and its source page's text; it returns why it failed, or None."""


def no_price(item: dict[str, Any], _page: str) -> str | None:
    if looks_like_price(str(item.get("value", ""))) or looks_like_price(str(item.get("quote", ""))):
        return NO_PRICES
    return None


def known_field(item: dict[str, Any], _page: str) -> str | None:
    if "field" in item and item["field"] not in FACT_FIELDS:
        return f"Unknown field {item['field']!r}"
    if "kind" in item and item["kind"] not in TAG_KINDS:
        return f"Unknown tag kind {item['kind']!r}"
    return None


def on_saved_page(item: dict[str, Any], page: str) -> str | None:
    """A text fact needs its quote on the saved page. A URL fact (website, pricing or About page) is
    checked by reading that page: it passes when the page could be read and the URL is on its site."""
    if item.get("field") in URL_FIELDS:
        value, source = urlparse(str(item["value"])), urlparse(str(item["source_url"]))
        if value.hostname != source.hostname:
            return "URL is not on the site of the page that was read"
        return None
    if not quote_on_page(str(item.get("quote", "")), page):
        return "Quote not found on the saved page"
    return None


CODE_CHECKS: tuple[Check, ...] = (known_field, no_price, on_saved_page)


def build_seed(
    drafts: Sequence[dict[str, Any]],
    fetcher: Fetcher,
    *,
    today: date,
    checks: Sequence[Check] = CODE_CHECKS,
    datasets: Sequence[dict[str, Any]] = (),
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Returns the seed (ready for `knowledge.rebuild`) and every rejected fact with its reason."""
    pages: dict[str, str | None] = {}

    def page_text(url: str) -> str | None:
        if url not in pages:
            try:
                pages[url] = html_to_markdown(fetcher.fetch(url).html)
            except FetchError:
                pages[url] = None
        return pages[url]

    check_names = {check: getattr(check, "__name__", repr(check)) for check in checks}
    companies, rejected = [], []
    for draft in drafts:
        kept: dict[str, list[dict[str, Any]]] = {"facts": [], "tags": []}
        for group in ("facts", "tags"):
            for item in draft.get(group, []):
                label = item.get("field") or item.get("kind", "")
                text = page_text(str(item["source_url"]))
                reason = "Page could not be read" if text is None else None
                for check in checks:
                    if reason:
                        break
                    reason = check(item, text or "")
                if reason:
                    rejected.append(
                        {"company": draft["id"], "item": f"{label}: {item.get('value')}", "reason": reason}
                    )
                    continue
                kept[group].append(
                    {**item, "source_date": today.isoformat(), "checked_by": [check_names[c] for c in checks]}
                )
        if kept["facts"] or kept["tags"]:
            companies.append(
                {"id": draft["id"], "name": draft["name"], "dataset": draft.get("dataset"), **kept}
            )
    return {"datasets": list(datasets), "companies": companies}, rejected
