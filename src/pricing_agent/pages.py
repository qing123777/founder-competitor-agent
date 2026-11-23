"""Saved pages: clean fetched HTML to Markdown (tables kept, images dropped), and check a quote is on it."""

from __future__ import annotations

import re
import unicodedata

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


def _chars(*code_points: int) -> str:
    return "".join(map(chr, code_points))


_TYPOGRAPHY = str.maketrans(
    {
        **dict.fromkeys(_chars(0x2018, 0x2019, 0x201A, 0x201B, 0x2032), "'"),  # curly single quotes, prime
        **dict.fromkeys(_chars(0x201C, 0x201D, 0x201E, 0x2033), '"'),  # curly double quotes, double prime
        **dict.fromkeys(_chars(0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2212), "-"),  # dashes, minus sign
        "|": " ",  # table cell borders, in our page text and in Markdown tables
    }
)


def _normalise(text: str) -> str:
    # NFKC turns non-breaking spaces into plain spaces.
    text = unicodedata.normalize("NFKC", text).translate(_TYPOGRAPHY)
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_on_page(quote: str, page_text: str) -> bool:
    """True when the quote appears word for word on the page, ignoring case, runs of whitespace, non-breaking
    spaces, curly quotes, dash styles and table cell borders."""
    q = _normalise(quote)
    return bool(q) and q in _normalise(page_text)
