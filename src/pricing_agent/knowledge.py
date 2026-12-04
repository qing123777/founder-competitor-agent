"""Knowledge base: a fixed directory of AI agent companies, rebuilt from the seed file in the repo.

Basic facts only (what each does, website, pricing and About page URLs, pricing unit) and tags (what it
does, customer type, pricing unit), each with a source and a date. No prices. The founder browses it on the
directory page; the agents read it through `KnowledgeBase`, whose connection is read-only, so they cannot
write to it. Only `rebuild` writes, from the seed file.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import DictRow

from pricing_agent.db import Database

FACT_FIELDS = ("what_it_does", "website", "pricing_page", "about_page", "pricing_unit")
URL_FIELDS = ("website", "pricing_page", "about_page")
TAG_KINDS = ("does", "customer", "pricing_unit")

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS kb_companies (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kb_facts (
    id BIGSERIAL PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES kb_companies (id) ON DELETE CASCADE,
    field TEXT NOT NULL CHECK (field IN ({", ".join(f"'{f}'" for f in FACT_FIELDS)})),
    value TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_date DATE NOT NULL,
    quote TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS kb_tags (
    id BIGSERIAL PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES kb_companies (id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ({", ".join(f"'{k}'" for k in TAG_KINDS)})),
    value TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_date DATE NOT NULL,
    quote TEXT NOT NULL DEFAULT ''
);
"""

# A price is never stored: search reads prices live on every run.
_PRICE = re.compile(r"[$€£¥]\s?\d|\d\s?(?:usd|eur|gbp)\b|\b(?:usd|eur|gbp|us\$)\s?\d", re.IGNORECASE)


NO_PRICES = "Prices are never stored in the knowledge base"


class SeedError(ValueError):
    """The seed file breaks a knowledge base rule."""


def looks_like_price(text: str) -> bool:
    return bool(_PRICE.search(text))


def load_seed(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _validate(seed: dict[str, Any]) -> None:
    for company in seed["companies"]:
        for fact in company["facts"]:
            if fact["field"] not in FACT_FIELDS:
                raise SeedError(f"{company['id']}: unknown field {fact['field']!r}")
        for tag in company["tags"]:
            if tag["kind"] not in TAG_KINDS:
                raise SeedError(f"{company['id']}: unknown tag kind {tag['kind']!r}")
        for item in [*company["facts"], *company["tags"]]:
            if looks_like_price(item["value"]):
                raise SeedError(f"{company['id']}: {NO_PRICES} ({item['value']!r})")
            if not item.get("source_url") or not item.get("source_date"):
                raise SeedError(f"{company['id']}: every fact needs a source and a date")


def init_schema(db: Database) -> None:
    with db.connect() as conn:
        conn.execute(SCHEMA)


def rebuild(db: Database, seed: dict[str, Any]) -> None:
    """Replace the whole knowledge base with the seed, in one transaction. The only writer."""
    _validate(seed)
    with db.connect() as conn:
        conn.execute(SCHEMA)
        conn.execute("TRUNCATE kb_tags, kb_facts, kb_companies")
        for company in seed["companies"]:
            conn.execute(
                "INSERT INTO kb_companies (id, name) VALUES (%s, %s)", (company["id"], company["name"])
            )
            for f in company["facts"]:
                conn.execute(
                    "INSERT INTO kb_facts (company_id, field, value, source_url, source_date, quote) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        company["id"],
                        f["field"],
                        f["value"],
                        f["source_url"],
                        f["source_date"],
                        f.get("quote", ""),
                    ),
                )
            for t in company["tags"]:
                conn.execute(
                    "INSERT INTO kb_tags (company_id, kind, value, source_url, source_date, quote) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        company["id"],
                        t["kind"],
                        t["value"],
                        t["source_url"],
                        t["source_date"],
                        t.get("quote", ""),
                    ),
                )


class KnowledgeBase:
    """Read-only access, for the directory page and the agents."""

    def __init__(self, db: Database) -> None:
        self.db = db

    @contextmanager
    def connect(self) -> Iterator[psycopg.Connection[DictRow]]:
        with self.db.connect() as conn:
            conn.read_only = True  # every transaction on this connection refuses writes
            yield conn

    def search(self, query: str = "", tags: Iterable[tuple[str, str]] = ()) -> list[dict[str, Any]]:
        """Companies matching the text and having every given tag. The text is read word by word (any case,
        in a name, fact or tag), so a description such as "AI customer support agent" finds a company that
        states only some of its words; companies matching more words come first."""
        wanted = list(dict.fromkeys(tags))
        where, params = [], []
        score, score_params = "0", []
        words = _search_words(query)
        if words:
            matches = [_WORD_MATCH] * len(words)
            score_params = [f"%{word}%" for word in words for _ in range(3)]
            score = " + ".join(f"{m}::int" for m in matches)
            # The score in SELECT and the match in WHERE take the same values; SELECT's come first.
            where.append(f"({' OR '.join(matches)})")
            params += score_params
        for kind, value in wanted:
            where.append(
                "EXISTS (SELECT 1 FROM kb_tags t WHERE t.company_id = c.id AND t.kind = %s AND t.value = %s)"
            )
            params += [kind, value]
        sql = f"SELECT c.id, c.name, {score} AS score FROM kb_companies c"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY score DESC, lower(c.name)"
        with self.connect() as conn:
            companies = conn.execute(sql, [*score_params, *params]).fetchall()  # pyright: ignore[reportArgumentType]
            ids = [c["id"] for c in companies]
            facts = conn.execute(
                "SELECT company_id, field, value, source_url, source_date FROM kb_facts "
                "WHERE company_id = ANY(%s) ORDER BY id",
                (ids,),
            ).fetchall()
            tag_rows = conn.execute(
                "SELECT company_id, kind, value, source_url, source_date FROM kb_tags "
                "WHERE company_id = ANY(%s) ORDER BY id",
                (ids,),
            ).fetchall()
        out = {c["id"]: {"id": c["id"], "name": c["name"], "facts": [], "tags": []} for c in companies}
        for row in facts:
            out[row["company_id"]]["facts"].append(_without_company_id(row))
        for row in tag_rows:
            out[row["company_id"]]["tags"].append(_without_company_id(row))
        return list(out.values())

    def all_tags(self) -> list[dict[str, str]]:
        """Every distinct tag, for the directory's filters."""
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT kind, value FROM kb_tags ORDER BY kind, value",
            ).fetchall()
        return [{"kind": r["kind"], "value": r["value"]} for r in rows]


# Words that fit nearly every company here (the knowledge base is about AI agent companies) or carry no
# meaning: alone they would match everything and rank nothing.
_COMMON_WORDS = frozenset(
    "a an and the for of to in on with by or your our my ai agent agents assistant tool tools software "
    "platform app apps solution solutions b2b saas company companies business businesses".split()
)


# One search word found in a company's name, one of its text facts, or one of its tags (any case). Web
# addresses are left out: every company has them, so "pricing" or "com" would match every company.
_WORD_MATCH = (
    "(c.name ILIKE %s"
    " OR EXISTS (SELECT 1 FROM kb_facts f WHERE f.company_id = c.id"
    f" AND f.field NOT IN ({', '.join(repr(f) for f in URL_FIELDS)}) AND f.value ILIKE %s)"
    " OR EXISTS (SELECT 1 FROM kb_tags t WHERE t.company_id = c.id AND t.value ILIKE %s))"
)


_MAX_WORDS = 10


def _search_words(query: str) -> list[str]:
    """The words of a search (any language), lower case, a plural reduced to its singular ("calls" finds
    "call"). Common words and words under 3 letters are left out, unless they are all the search has: one
    letter would match nearly every company."""
    words = list(dict.fromkeys(re.findall(r"[^\W_]+", query.casefold())))
    meaningful = [w for w in words if w not in _COMMON_WORDS and len(w) >= 3]
    fallback = [w for w in words if len(w) >= 2]  # "a" alone would match every company
    return [_singular(w) for w in meaningful or fallback][:_MAX_WORDS]


def _singular(word: str) -> str:
    """A plural made singular: "calls" becomes "call" and "agencies" "agency", but "class" and short words
    such as "bus" stay."""
    if len(word) <= 3 or not word.endswith("s") or word.endswith("ss"):
        return word
    return word[:-3] + "y" if word.endswith("ies") else word[:-1]


def _without_company_id(row: DictRow) -> dict[str, str]:
    item = {k: v for k, v in row.items() if k != "company_id"}
    item["source_date"] = row["source_date"].isoformat()
    return item


def parse_tags(raw: Iterable[str]) -> list[tuple[str, str]]:
    """`kind:value` strings, such as `customer:SMB`, to pairs; malformed ones are ignored."""
    pairs = []
    for item in raw:
        kind, sep, value = item.partition(":")
        if sep:
            pairs.append((kind, value))
    return pairs


# ---- the agents' read-only tool ----

SEARCH_TOOL_SCHEMA: dict[str, Any] = {
    "name": "search_knowledge_base",
    "description": (
        "Search the knowledge base of AI agent companies: what each does, its website, pricing and About "
        "page URLs, pricing unit and tags, each with a source and a date. It holds no prices. Read only."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Words to find in a company's name, facts or tags."},
            "tags": {
                "type": "array",
                "description": "Tags the company must all have, as kind:value, such as customer:SMB.",
                "items": {"type": "string"},
            },
        },
    },
}

MAX_AGENT_RESULTS = 8  # companies the agents' search tool returns: every fact costs model tokens

_served: KnowledgeBase | None = None


def serve_to_agents(kb: KnowledgeBase) -> None:
    """Point the agents' search tool at this knowledge base."""
    global _served
    _served = kb


def search_tool(args: dict[str, Any], **_: Any) -> str:
    if _served is None:
        return json.dumps({"error": "The knowledge base is not available."})
    companies = _served.search(str(args.get("query") or ""), parse_tags(args.get("tags") or []))
    return json.dumps({"companies": companies[:MAX_AGENT_RESULTS]})
