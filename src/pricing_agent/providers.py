"""Providers: the system's boundary with the outside world (seam 2). Tests swap in fakes here."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from pricing_agent.fallback import ProviderSwitch

NO_SAVED_COPY = "Page could not be read: no saved copy of it"


@dataclass(frozen=True)
class FetchedPage:
    url: str
    html: str
    switches: tuple[ProviderSwitch, ...] = ()


class FetchError(Exception):
    """The page could not be read: `reason` is shown to the founder, `access_state` goes on the source."""

    def __init__(
        self, reason: str, access_state: str = "unreachable", switches: tuple[ProviderSwitch, ...] = ()
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.access_state = access_state
        self.switches = switches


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
            raise FetchError(NO_SAVED_COPY)
        return FetchedPage(url=url, html=(self.root / name).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    api_key: str = field(repr=False)
    model: str
    name: str = "LLM"
