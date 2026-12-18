"""The saved page text keeps what a browser shows. A declarative shadow root (`<template shadowrootmode>`)
is shown, so its text is kept; any other `<template>` is not shown, so it is dropped. Gorgias's pricing
page holds its plan prices in shadow roots, and Scout missed them (evaluation 2026-12-18)."""

from __future__ import annotations

from pricing_agent.pages import html_to_markdown

GORGIAS_LIKE = """<html><body><h1>Pricing</h1>
<p>Helpdesk scales from 50 to 5,000 tickets a month, never priced per agent.</p>
<code-island><template shadowrootmode="open"><section><article>
<h3>Starter</h3><div><span>$40</span>/mo Billed monthly</div>
</article><article><h3>Basic</h3><div><span>$90</span>/mo Billed monthly</div></article></section></template>
</code-island>
<template id="row"><p>$999 hidden template row</p></template>
</body></html>"""


def test_text_in_a_declarative_shadow_root_is_kept() -> None:
    text = html_to_markdown(GORGIAS_LIKE)
    assert "$40" in text
    assert "$90" in text
    assert "never priced per agent" in text


def test_a_template_the_browser_does_not_show_is_still_dropped() -> None:
    assert "$999" not in html_to_markdown(GORGIAS_LIKE)
