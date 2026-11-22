"""Saved pages: turn fetched HTML into readable text, and check that a quote is really on the page."""

from __future__ import annotations

import re
import unicodedata
from html.parser import HTMLParser

_BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "br", "table"}
_SKIP = {"script", "style", "noscript", "template"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP:
            self._skip += 1
        elif tag in _BLOCK:
            self.parts.append("\n")
        elif tag in {"td", "th"}:
            self.parts.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP and self._skip:
            self._skip -= 1
        elif tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    """Readable page text with one block per line. Full Markdown cleaning (tables kept) comes later."""
    parser = _TextExtractor()
    parser.feed(html)
    lines = (re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in "".join(parser.parts).split("\n"))
    return "\n".join(line for line in lines if line)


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
