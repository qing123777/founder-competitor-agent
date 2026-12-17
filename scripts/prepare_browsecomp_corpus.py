"""Build a local SQLite FTS5 index from an explicitly supplied BrowseComp-Plus corpus JSONL."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path


def _records(path: Path) -> Iterator[Mapping[str, object]]:
    if not path.is_file():
        raise ValueError(f"corpus source does not exist: {path}")
    with path.open(encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{number}: expected one JSON object")
            yield value


def _text(record: Mapping[str, object], name: str) -> str:
    value = record.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"corpus {name} must be a non-empty string")
    return value.strip()


def build(source: Path, output: Path, revision: str) -> int:
    if output.exists():
        raise FileExistsError(f"refusing to overwrite {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(output)
    count = 0
    digest = hashlib.sha256()
    try:
        connection.execute("CREATE VIRTUAL TABLE documents USING fts5(docid UNINDEXED, text, url UNINDEXED)")
        connection.execute("CREATE TABLE metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
        batch: list[tuple[str, str, str]] = []
        seen: set[str] = set()
        for record in _records(source):
            docid, text = _text(record, "docid"), _text(record, "text")
            if docid in seen:
                raise ValueError(f"duplicate corpus docid: {docid}")
            seen.add(docid)
            url = record.get("url")
            if url is not None and not isinstance(url, str):
                raise ValueError("corpus url must be a string or null")
            batch.append((docid, text, url or ""))
            digest.update(f"{docid}\0{text}\0{url or ''}\n".encode())
            if len(batch) >= 1000:
                connection.executemany("INSERT INTO documents(docid, text, url) VALUES (?, ?, ?)", batch)
                count += len(batch)
                batch.clear()
        if batch:
            connection.executemany("INSERT INTO documents(docid, text, url) VALUES (?, ?, ?)", batch)
            count += len(batch)
        if not count:
            raise ValueError("corpus source contained no documents")
        connection.executemany(
            "INSERT INTO metadata(name, value) VALUES (?, ?)",
            (("revision", revision), ("document_count", str(count)), ("content_sha256", digest.hexdigest())),
        )
        connection.commit()
    except Exception:
        connection.close()
        output.unlink(missing_ok=True)
        raise
    connection.close()
    return count


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args(argv)
    count = build(args.source, args.output, args.revision)
    print(f"Indexed {count} fixed-corpus documents in {args.output}")


if __name__ == "__main__":
    main()
