"""Saved pages: clean fetched HTML to Markdown (tables kept, images dropped), and check a quote is on it."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup
from markdownify import markdownify

# Not page text: dropped with their contents. Images are never kept (prices only in images are out of scope).
_DROP = [
    "head",
    "script",
    "style",
    "noscript",
    "template",
    "svg",
    "img",
    "picture",
    "iframe",
    "canvas",
    "video",
]
# Inline markup removed but its text kept, so a quote copied from the page text still matches it.
_UNWRAP = ["a", "b", "strong", "em", "i", "u", "span", "small", "sup", "sub"]


def html_to_markdown(html: str) -> str:
    """The page as Markdown: headings, lists and tables kept; scripts, styles, images and links dropped."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(_DROP):
        tag.decompose()
    markdown = markdownify(
        str(soup),
        heading_style="ATX",
        strip=_UNWRAP,
        escape_asterisks=False,
        escape_underscores=False,
        escape_misc=False,
    )
    lines = (re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in markdown.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_on_page(quote: str, page_text: str) -> bool:
    """True when the quote appears on the page, ignoring case and runs of whitespace."""
    q = _normalise(quote)
    return bool(q) and q in _normalise(page_text)
