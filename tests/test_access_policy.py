from __future__ import annotations

import pytest

from pricing_agent.access_policy import TERMS_BLOCKED, PolicyFetcher, terms_policy
from pricing_agent.providers import FetchedPage, FetchError


@pytest.mark.parametrize(
    ("url", "domain"),
    [
        ("https://callin.io/pricing", "callin.io"),
        ("https://www.chatfuel.com/pricing", "chatfuel.com"),
        ("https://app.tidio.com/pricing", "tidio.com"),
        ("https://www.intercom.com/pricing", "intercom.com"),
        ("https://www.voiceflow.com/pricing", "voiceflow.com"),
        ("https://www.lindy.ai/pricing", "lindy.ai"),
        ("https://sitegpt.ai/pricing", "sitegpt.ai"),
        ("https://crisp.chat/en/pricing/", "crisp.chat"),
    ],
)
def test_reviewed_terms_policy_matches_vendor_subdomains(url: str, domain: str) -> None:
    policy = terms_policy(url)

    assert policy is not None
    assert policy.domain == domain
    assert policy.terms_url.startswith("https://")


def test_terms_policy_does_not_block_unreviewed_or_lookalike_hosts() -> None:
    assert terms_policy("https://example.com/pricing") is None
    assert terms_policy("https://tidio.com.attacker.example/pricing") is None
    assert terms_policy("mailto:hello@tidio.com") is None


class _MustNotFetch:
    def fetch(self, url: str) -> FetchedPage:
        raise AssertionError(f"underlying fetcher must not receive {url}")


def test_policy_fetcher_blocks_before_any_underlying_fetch() -> None:
    with pytest.raises(FetchError) as raised:
        PolicyFetcher(_MustNotFetch()).fetch("https://www.tidio.com/pricing/")

    assert raised.value.reason == TERMS_BLOCKED
    assert raised.value.access_state == "blocked"
