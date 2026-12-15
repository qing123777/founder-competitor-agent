"""Which pages count as the competitor's own: `source_type_for`."""

from __future__ import annotations

import pytest

from pricing_agent.labels import source_type_for


@pytest.mark.parametrize(
    ("page", "competitor"),
    [
        ("https://fernly.example/pricing", "https://fernly.example"),
        ("https://www.fernly.example/pricing", "https://fernly.example"),
        ("https://help.fernly.example/plans", "https://fernly.example"),
        # Search found the help site first; the company's main site is still its own (Laxis, 2026-12-15).
        ("https://laxis.com/pricing", "https://help.laxis.com"),
        ("https://fernly.co.uk/pricing", "https://app.fernly.co.uk"),
    ],
)
def test_a_page_on_the_competitor_s_site_or_the_site_above_it_is_official(page: str, competitor: str) -> None:
    assert source_type_for(page, competitor) == "official"


@pytest.mark.parametrize(
    ("page", "competitor"),
    [
        ("https://g2.example/products/fernly", "https://fernly.example"),
        ("https://help.laxis.com/pricing", "https://otherlaxis.com"),
        # A shared host or a public suffix above the site belongs to no single company.
        ("https://github.io/pricing", "https://fernly.github.io"),
        ("https://co.uk/pricing", "https://fernly.co.uk"),
        ("https://other.fernly.example/pricing", "https://app.fernly.example.github.io"),
    ],
)
def test_a_page_on_another_site_is_third_party(page: str, competitor: str) -> None:
    assert source_type_for(page, competitor) == "third-party"
