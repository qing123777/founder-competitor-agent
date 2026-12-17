"""Bounded fixed-corpus search runner for the reduced BrowseComp-Plus diagnostic."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from pricing_agent.benchmark_llm import JSONModel
from pricing_agent.browsecomp_evaluation import (
    BrowseCompDecision,
    BrowseCompInput,
    CorpusDocument,
    FixedCorpus,
)

_TOKEN = re.compile(r"[\w-]{2,}", re.UNICODE)
SYSTEM_PROMPT = """Answer a difficult research question using only a fixed local corpus.
On each turn return one JSON object and no other text.
To search: {"action":"search","query":"short retrieval query"}.
To finish: {"action":"answer","answer":"concise answer","citations":["docid", ...]}.
Every cited docid must appear in the retrieved documents. Do not use outside knowledge."""


class SQLiteFTSCorpus:
    """Read a prepared FTS5 corpus without modifying it."""

    def __init__(self, path: Path) -> None:
        if not path.is_file():
            raise ValueError(f"prepared corpus does not exist: {path}")
        self.connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        try:
            self.connection.execute("SELECT 1 FROM documents LIMIT 1").fetchone()
        except sqlite3.DatabaseError as exc:
            self.connection.close()
            raise ValueError(f"{path}: not a prepared BrowseComp corpus") from exc

    def close(self) -> None:
        self.connection.close()

    def contains(self, doc_id: str) -> bool:
        return (
            self.connection.execute("SELECT 1 FROM documents WHERE docid = ? LIMIT 1", (doc_id,)).fetchone()
            is not None
        )

    def read(self, doc_id: str) -> CorpusDocument:
        row = self.connection.execute(
            "SELECT docid, text, url FROM documents WHERE docid = ?", (doc_id,)
        ).fetchone()
        if row is None:
            raise KeyError(doc_id)
        return CorpusDocument(str(row[0]), str(row[1]), str(row[2]) if row[2] else None)

    def search(self, query: str, limit: int) -> list[CorpusDocument]:
        if limit < 1:
            return []
        terms = list(dict.fromkeys(token.casefold() for token in _TOKEN.findall(query)))[:16]
        if not terms:
            return []
        expression = " OR ".join(f'"{term.replace(chr(34), "")}"' for term in terms)
        rows = self.connection.execute(
            "SELECT docid, text, url FROM documents WHERE documents MATCH ? ORDER BY bm25(documents) LIMIT ?",
            (expression, limit),
        ).fetchall()
        return [CorpusDocument(str(row[0]), str(row[1]), str(row[2]) if row[2] else None) for row in rows]


@dataclass(frozen=True)
class LLMBrowseCompAgent:
    model: JSONModel
    max_turns: int = 8
    results_per_search: int = 5
    document_chars: int = 3500

    def __post_init__(self) -> None:
        if self.max_turns < 1:
            raise ValueError("max_turns must be positive")

    def answer(self, case: BrowseCompInput, corpus: FixedCorpus) -> BrowseCompDecision:
        retrieved: list[CorpusDocument] = []
        seen: set[str] = set()
        for turn in range(self.max_turns):
            final = turn == self.max_turns - 1
            documents = "\n\n".join(
                f"[{document.id}]\n{document.text[: self.document_chars]}" for document in retrieved
            )
            instruction = (
                "This is the final turn: return action=answer now."
                if final
                else "Search again if the retrieved text is insufficient."
            )
            raw = self.model.ask(
                SYSTEM_PROMPT,
                f"Question:\n{case.query}\n\nRetrieved documents:\n{documents or '(none)'}\n\n{instruction}",
            )
            action = raw.get("action")
            if action == "search" and not final:
                query = raw.get("query")
                if not isinstance(query, str) or not query.strip():
                    raise ValueError("BrowseComp search action requires a non-empty query")
                for document in corpus.search(query, self.results_per_search):
                    if document.id not in seen:
                        retrieved.append(document)
                        seen.add(document.id)
                continue
            if action == "answer":
                answer = raw.get("answer")
                citations = raw.get("citations", [])
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError("BrowseComp answer action requires a non-empty answer")
                if not isinstance(citations, list) or not all(isinstance(item, str) for item in citations):
                    raise ValueError("BrowseComp citations must be a list of document IDs")
                return BrowseCompDecision(
                    answer.strip(),
                    tuple(document.id for document in retrieved),
                    tuple(item.strip() for item in citations if item.strip()),
                )
            if final:
                break
            raise ValueError("BrowseComp model action must be search or answer")
        return BrowseCompDecision(
            "Unable to determine from the retrieved fixed corpus.",
            tuple(document.id for document in retrieved),
            (),
        )
