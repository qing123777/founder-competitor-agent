"""Competitor proposal: before any price search, the main agent proposes competitors, and code ranks them by
how many knowledge base tags (what it does, customer type, pricing unit) they share with the founder's
product, keeping a small ranked candidate pool. The founder initially sees and may confirm at most
`MAX_COMPETITORS`; the remaining candidates can be revealed without another search, or a separate discovery
pass can append another deduplicated pool.

The main agent reads the founder's description and picks the product's tags, then names candidates from the
knowledge base and from web search. Code decides the rest: a knowledge base company's tags, website and
pricing page come from the knowledge base, so the model cannot inflate them; every knowledge base company is
ranked (not only the ones the model named); and a company not in the knowledge base is kept only when web
search returned its site or pricing page in this proposal. That company's tags are the model's reading of
what it found, unchecked, and the UI says so. A candidate must do what the product does (share a "does"
tag): sharing only the customer type or pricing unit is no reason to compare prices (#46).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from pricing_agent.knowledge import TAG_KINDS

MAX_COMPETITORS = 3
MAX_CANDIDATES = 8
MAX_EXPANSION_CANDIDATES = 10
KB = "knowledge base"
WEB = "web search"

PROPOSE_TOOL_SCHEMA: dict[str, Any] = {
    "name": "propose_competitors",
    "description": (
        "Propose the founder's competitors, once, after reading the knowledge base and searching the web. "
        "Code ranks them by shared tags and shows them to the founder, who confirms or edits the list."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "ai_agent": {
                "type": "boolean",
                "description": "False only when the founder's product is clearly not an AI agent product "
                "(no AI model does work for its users); when in doubt, true. False means it is outside "
                "this service, and no competitor is proposed.",
            },
            "product_tags": {
                "type": "array",
                "description": "The founder's product as kind:value tags (kinds: does, customer, "
                "pricing_unit). Reuse a knowledge base value, word for word, whenever it describes the "
                "product; only when none does, write your own plain value, such as does:flashcards.",
                "items": {"type": "string"},
            },
            "competitors": {
                "type": "array",
                "description": "Candidates, closest first. A knowledge base company by kb_id; a company "
                "found only by web search with its name, website or pricing_url, what it does, and its tags.",
                "items": {
                    "type": "object",
                    "properties": {
                        "kb_id": {"type": "string"},
                        "name": {"type": "string"},
                        "website": {"type": "string"},
                        "pricing_url": {"type": "string"},
                        "what_it_does": {"type": "string"},
                        "tags": {"type": "array", "items": {"type": "string"}},
                    },
                },
            },
        },
        "required": ["ai_agent", "product_tags", "competitors"],
    },
}


def host(url: str) -> str:
    """A web address's host without `www.`, lower case; empty for anything that is not a web address."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return ""
    name = parsed.hostname.lower()
    return name[4:] if name.startswith("www.") else name


def _tag(raw: Any) -> tuple[str, str] | None:
    kind, sep, value = str(raw).partition(":")
    kind, value = kind.strip(), value.strip()
    return (kind, value) if sep and kind in TAG_KINDS and value else None


def parse_tags(raw: Any) -> list[tuple[str, str]]:
    """kind:value strings to pairs, dropping malformed ones, unknown kinds and repeats."""
    items = raw if isinstance(raw, list) else []
    return list(dict.fromkeys(t for t in (_tag(r) for r in items) if t))


def _key(tag: tuple[str, str]) -> tuple[str, str]:
    return tag[0], tag[1].casefold()


@dataclass
class Candidate:
    name: str
    origin: str
    pricing_url: str
    website: str = ""
    what_it_does: str = ""
    kb_id: str | None = None
    tags: list[tuple[str, str]] = field(default_factory=list)
    overlap: list[tuple[str, str]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kb_id": self.kb_id,
            "name": self.name,
            "origin": self.origin,
            "website": self.website,
            "pricing_url": self.pricing_url,
            "what_it_does": self.what_it_does,
            "tags": [{"kind": k, "value": v} for k, v in self.tags],
            "overlap": [{"kind": k, "value": v} for k, v in self.overlap],
        }


def _other_work(candidate: Candidate, wanted: set[tuple[str, str]]) -> int:
    """How many things the company does that the product does not: an agent platform that also does customer
    support is a weaker match for a support product than a support company."""
    return sum(1 for t in candidate.tags if t[0] == "does" and _key(t) not in wanted)


def _from_kb(company: dict[str, Any]) -> Candidate:
    facts = {f["field"]: f["value"] for f in company["facts"]}
    website = facts.get("website", "")
    return Candidate(
        name=company["name"],
        origin=KB,
        kb_id=company["id"],
        website=website,
        pricing_url=facts.get("pricing_page") or website,
        what_it_does=facts.get("what_it_does", ""),
        tags=[(t["kind"], t["value"]) for t in company["tags"]],
    )


def does_match(product_tags: Sequence[tuple[str, str]], candidate: Candidate) -> bool:
    """Whether the candidate does something the product does."""
    wanted = {_key(t) for t in product_tags if t[0] == "does"}
    return any(_key(t) in wanted for t in candidate.tags if t[0] == "does")


def directory_has_match(
    product_tags: Sequence[tuple[str, str]], kb_companies: Sequence[dict[str, Any]]
) -> bool:
    """Whether any knowledge base company does what the product does."""
    return any(does_match(product_tags, _from_kb(c)) for c in kb_companies)


def rank(
    product_tags: Sequence[tuple[str, str]],
    proposed: Iterable[dict[str, Any]],
    kb_companies: Sequence[dict[str, Any]],
    searched_hosts: set[str],
    *,
    limit: int = MAX_CANDIDATES,
    excluded_kb_ids: set[str] | None = None,
    excluded_hosts: set[str] | None = None,
    excluded_names: set[str] | None = None,
) -> list[Candidate]:
    """Up to `limit` candidates that do what the product does, most shared tags first; ties go to
    the ones the model named, in its order, then to the ones that do least besides what the product does,
    then by name. `kb_companies` are knowledge base rows as `KnowledgeBase.search` returns them."""
    excluded_kb_ids = excluded_kb_ids or set()
    excluded_hosts = excluded_hosts or set()
    excluded_names = {name.casefold() for name in (excluded_names or set())}
    by_id = {c["id"]: c for c in kb_companies}
    by_host = {host(f["value"]): c for c in kb_companies for f in c["facts"] if f["field"] == "website"}
    named: dict[str, int] = {}  # candidate key -> the model's order
    web: dict[str, Candidate] = {}
    for item in proposed:
        if not isinstance(item, dict):
            continue
        site = str(item.get("website") or "")
        pricing = str(item.get("pricing_url") or "")
        kb_row = by_id.get(str(item.get("kb_id") or "")) or by_host.get(host(site) or host(pricing))
        if kb_row is not None:
            named.setdefault(kb_row["id"], len(named))
            continue
        name = str(item.get("name") or "").strip()
        found = [h for h in (host(site), host(pricing)) if h and h in searched_hosts]
        place = found[0] if found else ""
        if not name or not place or place in web:
            continue  # only companies whose site or pricing page web search actually returned
        web[place] = Candidate(
            name=name,
            origin=WEB,
            website=site if host(site) else "",
            pricing_url=pricing if host(pricing) else site,
            what_it_does=str(item.get("what_it_does") or ""),
            tags=parse_tags(item.get("tags")),
        )
        named.setdefault(place, len(named))

    wanted = {_key(t) for t in product_tags}
    pool = [(c["id"], _from_kb(c)) for c in kb_companies] + list(web.items())
    for _, candidate in pool:
        candidate.overlap = [t for t in candidate.tags if _key(t) in wanted]

    def included(item: tuple[str, Candidate]) -> bool:
        _, candidate = item
        return (
            does_match(product_tags, candidate)
            and (candidate.kb_id is None or candidate.kb_id not in excluded_kb_ids)
            and host(candidate.website or candidate.pricing_url) not in excluded_hosts
            and candidate.name.casefold() not in excluded_names
        )

    ranked = sorted(
        (item for item in pool if included(item)),
        key=lambda item: (
            -len(item[1].overlap),
            named.get(item[0], len(named)),
            _other_work(item[1], wanted),
            item[1].name.casefold(),
        ),
    )
    return [candidate for _, candidate in ranked[:limit]]
