"""Providers: the system's boundary with the outside world (seam 2). Tests swap in fakes here."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx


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


class NLIError(Exception):
    """The NLI provider could not score the pair."""


class NLI(Protocol):
    def entailment(self, premise: str, hypothesis: str) -> float:
        """Probability, from 0 to 1, that the premise (the quote) supports the hypothesis (the claim)."""
        ...


class HttpNLI:
    """An NLI model behind HTTP, in the Hugging Face text-classification format: it takes
    `{"inputs": {"text": premise, "text_pair": hypothesis}}` and returns a score per label. Any server that
    speaks it works, such as a self-hosted `cross-encoder/nli-deberta-v3-small`."""

    def __init__(self, url: str, api_key: str | None = None, timeout: float = 30) -> None:
        self.url = url
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.timeout = timeout

    def entailment(self, premise: str, hypothesis: str) -> float:
        try:
            res = httpx.post(
                self.url,
                json={"inputs": {"text": premise, "text_pair": hypothesis}},
                headers=self.headers,
                timeout=self.timeout,
            )
            res.raise_for_status()
            scores = res.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise NLIError(f"NLI request failed: {exc}") from exc
        if isinstance(scores, list) and scores and isinstance(scores[0], list):
            scores = scores[0]  # some servers wrap one pair's scores in a batch list
        for item in scores if isinstance(scores, list) else []:
            if isinstance(item, dict) and "entail" in str(item.get("label", "")).lower():
                return float(item["score"])
        raise NLIError(f"NLI response has no entailment score: {str(scores)[:200]}")


class NoNLI:
    """Used when no NLI provider is configured: no claim can pass the support check."""

    def entailment(self, premise: str, hypothesis: str) -> float:
        raise NLIError("No NLI provider is configured.")
