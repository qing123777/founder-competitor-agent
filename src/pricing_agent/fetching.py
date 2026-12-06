"""Live page fetch: a plain fetch first, then one retry through Scrapfly when a bot check blocks it.

A login page is never logged into and never retried. Every outcome that is not a readable page raises
FetchError with the source's access state and the reason shown to the founder.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from pricing_agent import usage
from pricing_agent.fallback import NONE_LEFT, ProviderSwitch, log_switch
from pricing_agent.providers import ArchivedCopy, FetchedPage, FetchError, wayback_day

log = logging.getLogger(__name__)

AGENT_NAME = "PricingEvidenceAgent"
# httpx logs each request URL at INFO, and Scrapfly takes its key in the URL: keep those lines out of the log.
logging.getLogger("httpx").setLevel(logging.WARNING)

USER_AGENT = f"Mozilla/5.0 (compatible; {AGENT_NAME}/0.1)"
PLAIN = "plain fetch"
SCRAPFLY = "Scrapfly"
SCRAPFLY_ENDPOINT = "https://api.scrapfly.io/scrape"
WAYBACK_ENDPOINT = "https://archive.org/wayback/available"

BOT_CHECK = "Blocked by a bot check"
NEEDS_LOGIN = "Needs login"
ROBOTS = "The site's robots.txt asks agents not to read this page"
NOT_REACHED = "Page could not be read: the site could not be reached"

# Seen on challenge pages. Cloudflare also injects /cdn-cgi/challenge-platform/ into normal pages, so on a
# 200 answer only the challenge page's own wording counts.
_CHALLENGE_WORDS = ("<title>just a moment", "verify you are human", "checking your browser", "cf-chl-")
_BLOCK_WORDS = (*_CHALLENGE_WORDS, "captcha", "challenge-platform", "_incapsula_", "datadome", "perimeterx")
_LOGIN_PATH = re.compile(r"/(log-?in|sign-?in|signin|auth|sso)(/|$)", re.IGNORECASE)
_PASSWORD_INPUT = re.compile(r"<input[^>]+type\s*=\s*[\"']?password", re.IGNORECASE)


@dataclass(frozen=True)
class Response:
    status: int
    url: str
    html: str
    headers: Mapping[str, str] = field(default_factory=dict)


class ScrapflyError(Exception):
    """Scrapfly could not return the page. The message never contains the key."""


def _is_bot_check(res: Response) -> bool:
    head = res.html[:50_000].lower()
    if res.headers.get("cf-mitigated", "").lower() == "challenge":
        return True
    if res.status in (403, 429):  # a refusal from any bot shield (Cloudflare, Akamai...) is worth one retry
        return True
    if res.status == 503:
        server = res.headers.get("server", "").lower()
        return "cloudflare" in server or any(word in head for word in _BLOCK_WORDS)
    return res.status < 300 and any(word in head for word in _CHALLENGE_WORDS)


def _is_login(requested: str, res: Response) -> bool:
    if res.status == 401:
        return True
    moved_to_login = res.url != requested and bool(_LOGIN_PATH.search(urlparse(res.url).path))
    return moved_to_login or (
        res.status < 300 and bool(_PASSWORD_INPUT.search(res.html)) and len(res.html) < 20_000
    )


def _verdict(requested: str, res: Response) -> FetchError | None:
    """None when the page is readable; otherwise the error to raise."""
    if _is_login(requested, res):
        return FetchError(NEEDS_LOGIN, "blocked")
    if _is_bot_check(res):
        return FetchError(BOT_CHECK, "blocked")
    if res.status >= 400:
        return FetchError(f"Page could not be read: the site answered HTTP {res.status}")
    return None


class PlainFetch:
    def __init__(self, timeout: float = 20) -> None:
        self.timeout = timeout

    def _client(self) -> httpx.Client:
        return httpx.Client(follow_redirects=True, timeout=self.timeout, headers={"User-Agent": USER_AGENT})

    def allowed(self, url: str) -> bool:
        """Follow robots.txt. A missing or unreadable robots.txt allows the page."""
        parts = urlparse(url)
        try:
            with self._client() as client:
                res = client.get(f"{parts.scheme}://{parts.netloc}/robots.txt")
        except httpx.HTTPError:
            return True
        if res.status_code != 200:
            return True
        rules = RobotFileParser()
        rules.parse(res.text.splitlines())
        return rules.can_fetch(AGENT_NAME, url)

    def get(self, url: str) -> Response:
        with self._client() as client:
            res = client.get(url)
        headers = {name.lower(): value for name, value in res.headers.items()}
        return Response(res.status_code, str(res.url), res.text, headers)


class Scrapfly:
    """Scrapfly's free tier, only to get past bot checks. The key goes to Scrapfly and nowhere else."""

    def __init__(self, api_key: str, endpoint: str = SCRAPFLY_ENDPOINT, timeout: float = 90) -> None:
        self.api_key = api_key
        self.endpoint = endpoint
        self.timeout = timeout

    def get(self, url: str) -> Response:
        params = {"key": self.api_key, "url": url, "asp": "true"}
        try:
            res = httpx.get(self.endpoint, params=params, timeout=self.timeout)
        except httpx.HTTPError as exc:  # the message would hold the request URL, and with it the key
            raise ScrapflyError(f"Scrapfly could not be reached ({type(exc).__name__})") from None
        if res.status_code == 429:
            raise ScrapflyError("Scrapfly free quota used up or too busy (HTTP 429)")
        if res.status_code in (401, 402, 403):
            raise ScrapflyError(f"Scrapfly refused the request (HTTP {res.status_code})")
        if res.status_code == 422:
            raise ScrapflyError("Scrapfly could not get past the bot check (HTTP 422)")
        if res.status_code != 200:
            raise ScrapflyError(f"Scrapfly failed (HTTP {res.status_code})")
        try:
            result = res.json()["result"]
            return Response(
                int(result.get("status_code") or 200), str(result.get("url") or url), result["content"]
            )
        except (ValueError, KeyError, TypeError):
            raise ScrapflyError("Scrapfly sent an answer we could not read") from None


class LiveFetcher:
    """The fetch chain: plain fetch, then Scrapfly once for a bot check; never a login."""

    def __init__(self, plain: PlainFetch | None = None, scrapfly: Scrapfly | None = None) -> None:
        self.plain = plain or PlainFetch()
        self.scrapfly = scrapfly

    def fetch(self, url: str) -> FetchedPage:
        if not self.plain.allowed(url):
            raise FetchError(ROBOTS, "blocked")
        try:
            res = self.plain.get(url)
        except httpx.HTTPError:
            raise FetchError(NOT_REACHED) from None
        error = _verdict(url, res)
        if error is None:
            return FetchedPage(url=url, html=res.html)
        if error.reason != BOT_CHECK:
            raise error
        if self.scrapfly is None:
            raise FetchError(
                BOT_CHECK, "blocked", (log_switch(ProviderSwitch("fetch", PLAIN, NONE_LEFT, BOT_CHECK)),)
            )

        switches = (log_switch(ProviderSwitch("fetch", PLAIN, SCRAPFLY, BOT_CHECK)),)
        try:
            usage.count_service(usage.SCRAPFLY)
            retried = self.scrapfly.get(url)
        except ScrapflyError as exc:
            raise FetchError(
                f"{BOT_CHECK}; the retry through Scrapfly failed: {exc}", "blocked", switches
            ) from None
        error = _verdict(url, retried)
        if error is not None:
            raise FetchError(error.reason, error.access_state, switches)
        return FetchedPage(url=url, html=retried.html, switches=switches)


class WaybackArchive:
    """The Internet Archive's Wayback Machine availability API (free, no key): the newest archived copy of a
    page, fetched as the page was (the `id_` address leaves out the archive's own toolbar). Any failure
    means no copy: the claim then stays unknown with the official page's reason."""

    def __init__(self, endpoint: str = WAYBACK_ENDPOINT, timeout: float = 15) -> None:
        self.endpoint = endpoint
        self.timeout = timeout

    def latest(self, url: str) -> ArchivedCopy | None:
        headers = {"User-Agent": USER_AGENT}
        try:
            res = httpx.get(self.endpoint, params={"url": url}, headers=headers, timeout=self.timeout)
            closest = res.json()["archived_snapshots"].get("closest") or {}
            if not closest.get("available") or str(closest.get("status")) != "200":
                return None
            stamp = str(closest["timestamp"])
            copy_url = str(closest["url"])
            raw = httpx.get(
                copy_url.replace(f"/{stamp}/", f"/{stamp}id_/", 1),
                headers=headers,
                timeout=self.timeout,
                follow_redirects=True,
            )
            if raw.status_code != 200:
                return None
            captured = wayback_day(stamp)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            log.warning("no archived copy of %s: the Wayback Machine could not be read", url)
            return None
        return ArchivedCopy(url=copy_url, html=raw.text, captured=captured)
