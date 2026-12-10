"""Citation URLs stay canonical when an upstream result contains a browser text fragment."""

from pricing_agent.citations import canonical_page_url


def test_a_text_highlight_fragment_is_not_saved_as_part_of_the_source_url() -> None:
    assert canonical_page_url("https://fernly.example/pricing#:~:text=Pro%20plan") == (
        "https://fernly.example/pricing"
    )
    assert canonical_page_url("https://fernly.example/pricing#plans:~:text=Pro%20plan") == (
        "https://fernly.example/pricing#plans"
    )


def test_a_normal_anchor_and_query_are_preserved() -> None:
    assert canonical_page_url(" https://fernly.example/pricing?period=yearly#plans ") == (
        "https://fernly.example/pricing?period=yearly#plans"
    )
