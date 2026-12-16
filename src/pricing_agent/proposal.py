"""Competitor proposal: before any price search, the main agent searches the web and proposes competitors, and
code ranks them by how many tags (what it does, customer type, pricing unit) they share with the founder's
product, keeping a small ranked candidate pool. The founder initially sees and may confirm at most
`MAX_COMPETITORS`; the remaining candidates can be revealed without another search, or a separate discovery
pass can append another deduplicated pool.

The main agent reads the founder's description and picks the product's tags, then names candidates found by
web search, each with its own tags, in the same call so both use the same words. Code decides the rest: a
candidate is kept only when web search returned its site or pricing page in this proposal, and it must do
what the product does (share a "does" tag): sharing only the customer type or pricing unit is no reason to
compare prices (#46). The tags are the model's reading of what it found, unchecked, and the UI says so.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

TAG_KINDS = ("does", "customer", "pricing_unit")

MAX_COMPETITORS = 3
MAX_CANDIDATES = 8
MAX_EXPANSION_CANDIDATES = 10
WEB = "web search"


PROPOSE_TOOL_SCHEMA: dict[str, Any] = {
    "name": "propose_competitors",
    "description": (
        "Propose the founder's competitors, once, after searching the web. "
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
                "pricing_unit), in short plain words, such as does:customer support. Tag each "
                "competitor with the same words wherever they fit, so shared tags match.",
                "items": {"type": "string"},
            },
            "competitors": {
                "type": "array",
                "description": "Candidates found by web search, closest first: each with its name, "
                "website or pricing_url, what it does, and its tags.",
                "items": {
                    "type": "object",
                    "properties": {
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
    tags: list[tuple[str, str]] = field(default_factory=list)
    overlap: list[tuple[str, str]] = field(default_factory=list)
    # Set by the lightweight proposal preflight. None belongs to old runs and tests that skip the preflight.
    access_state: str | None = None
    access_reason: str | None = None

    def as_dict(self) -> dict[str, Any]:
        result = {
            "name": self.name,
            "origin": self.origin,
            "website": self.website,
            "pricing_url": self.pricing_url,
            "what_it_does": self.what_it_does,
            "tags": [{"kind": k, "value": v} for k, v in self.tags],
            "overlap": [{"kind": k, "value": v} for k, v in self.overlap],
        }
        if self.access_state is not None:
            result["access_state"] = self.access_state
            result["access_reason"] = self.access_reason
        return result


def does_match(product_tags: Sequence[tuple[str, str]], candidate: Candidate) -> bool:
    """Whether the candidate does something the product does."""
    wanted = {_key(t) for t in product_tags if t[0] == "does"}
    return any(_key(t) in wanted for t in candidate.tags if t[0] == "does")


def rank(
    product_tags: Sequence[tuple[str, str]],
    proposed: Iterable[dict[str, Any]],
    searched_hosts: set[str],
    *,
    limit: int = MAX_CANDIDATES,
    excluded_hosts: set[str] | None = None,
    excluded_names: set[str] | None = None,
) -> list[Candidate]:
    """Up to `limit` candidates that do what the product does, most shared tags first; ties go to
    the ones the model named first."""
    excluded_hosts = excluded_hosts or set()
    excluded_names = {name.casefold() for name in (excluded_names or set())}
    web: dict[str, Candidate] = {}  # by the host web search returned, in the model's order
    for item in proposed:
        if not isinstance(item, dict):
            continue
        site = str(item.get("website") or "")
        pricing = str(item.get("pricing_url") or "")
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

    wanted = {_key(t) for t in product_tags}
    pool = list(web.values())
    for candidate in pool:
        candidate.overlap = [t for t in candidate.tags if _key(t) in wanted]

    def included(candidate: Candidate) -> bool:
        return (
            does_match(product_tags, candidate)
            and host(candidate.website or candidate.pricing_url) not in excluded_hosts
            and candidate.name.casefold() not in excluded_names
        )

    ranked = sorted(
        (item for item in enumerate(pool) if included(item[1])),
        key=lambda item: (
            -len(item[1].overlap),
            item[0],
        ),
    )
    return [candidate for _, candidate in ranked[:limit]]
