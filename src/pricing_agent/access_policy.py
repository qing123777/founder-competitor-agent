"""Auditable site-access restrictions checked before any page fetch.

Robots rules are machine-readable and remain enforced by ``PlainFetch``. Some sites also publish broader
terms that prohibit automated scraping or crawling even when their robots file or HTTP response permits a
request. Those restrictions need an explicit, reviewed registry: inferring legal permission from page text at
runtime would be unreliable and would itself require fetching the site first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit

from pricing_agent.providers import FetchedPage, Fetcher, FetchError

TERMS_BLOCKED = "The site's terms prohibit automated scraping or crawling"


@dataclass(frozen=True)
class TermsPolicy:
    domain: str
    terms_url: str
    checked_on: date


# Recheck these records before a final demo and whenever a vendor changes its terms. Blocking is the safe
# default until a human removes or updates the corresponding reviewed record.
TERMS_POLICIES = (
    TermsPolicy("callin.io", "https://callin.io/legal-pages/terms", date(2026, 12, 17)),
    TermsPolicy("chatfuel.com", "https://chatfuel.com/terms-of-use", date(2026, 12, 17)),
    TermsPolicy("tidio.com", "https://www.tidio.com/terms/", date(2026, 12, 17)),
    TermsPolicy("intercom.com", "https://www.intercom.com/legal/acceptable-use-policy", date(2026, 12, 18)),
    TermsPolicy("voiceflow.com", "https://www.voiceflow.com/legal/terms", date(2026, 12, 18)),
    TermsPolicy("lindy.ai", "https://www.lindy.ai/terms-of-service", date(2026, 12, 18)),
    TermsPolicy("sitegpt.ai", "https://sitegpt.ai/legal/terms", date(2026, 12, 18)),
    TermsPolicy("crisp.chat", "https://crisp.chat/en/terms/", date(2026, 12, 18)),
)


def terms_policy(url: str) -> TermsPolicy | None:
    """Return the reviewed restriction for an HTTP(S) URL, including vendor subdomains."""
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"}:
        return None
    hostname = (parsed.hostname or "").casefold().rstrip(".")
    return next(
        (
            policy
            for policy in TERMS_POLICIES
            if hostname == policy.domain or hostname.endswith("." + policy.domain)
        ),
        None,
    )


@dataclass(frozen=True)
class PolicyFetcher:
    """Apply reviewed terms restrictions before fixture, HTTP, robots, or scraping-provider access."""

    inner: Fetcher

    def fetch(self, url: str) -> FetchedPage:
        if terms_policy(url) is not None:
            raise FetchError(TERMS_BLOCKED, "blocked")
        return self.inner.fetch(url)
