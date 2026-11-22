"""Providers: the system's boundary with the outside world (seam 2). Tests swap in fakes here."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class FetchedPage:
    url: str
    html: str


class FetchError(Exception):
    """The page could not be read."""


class Fetcher(Protocol):
    def fetch(self, url: str) -> FetchedPage: ...


class SavedPageFetcher:
    """Reads pages from a folder of saved pages; `index.json` maps each URL to a file."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def fetch(self, url: str) -> FetchedPage:
        index_file = self.root / "index.json"
        index = json.loads(index_file.read_text()) if index_file.exists() else {}
        name = index.get(url)
        if not name:
            raise FetchError(f"No saved page for {url}")
        return FetchedPage(url=url, html=(self.root / name).read_text(encoding="utf-8"))


class NoFetcher:
    """Used until real fetching exists: every page is unreadable."""

    def fetch(self, url: str) -> FetchedPage:
        raise FetchError("No fetch provider is configured.")


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    api_key: str
    model: str
