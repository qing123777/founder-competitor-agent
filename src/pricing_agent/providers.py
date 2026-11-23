"""Providers: the system's boundary with the outside world (seam 2). Tests swap in fakes here."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import httpx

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
