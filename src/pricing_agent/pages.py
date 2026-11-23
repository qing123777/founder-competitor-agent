"""Saved pages: clean fetched HTML to Markdown (tables kept, images dropped), check a quote is on it, and
read what the label rules need from a page: its date, and whether it shows a price at all."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from bs4 import BeautifulSoup
from bs4.element import Tag
from htmldate import find_date
from markdownify import markdownify
from price_parser import Price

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


def page_date(html: str) -> date | None:
    """The date the page says it was last updated, from its markup only (meta tags, `<time>`, structured
    data). The page's own text is not searched: a copyright year or a date in a plan's text is not the
    page's date. None when the page states no date."""
    try:
        found = find_date(html, original_date=False, extensive_search=False)
    except Exception:  # htmldate fails on some broken markup; an undated page is the safe answer
        return None
    return date.fromisoformat(found) if found else None


_CURRENCY = r"(?:[$€£¥₹]|\b(?:USD|EUR|GBP|CAD|AUD|CHF|JPY|INR)\b)"
_MONEY = re.compile(rf"{_CURRENCY}\s?\d|\d(?:[.,]\d+)*\s?{_CURRENCY}")
_PRICE_HINT = re.compile(r"pric|plan|tier|per[ -_](?:month|seat|user)|[$€£]", re.IGNORECASE)


def shows_a_price(text: str) -> bool:
    """True when the page text states at least one amount of money."""
    return bool(_MONEY.search(text))


def price_only_in_image(html: str, text: str) -> bool:
    """True when the page text states no amount but an image looks like it shows the prices (its alt text,
    file name, title or class mentions prices or plans). The image is never read."""
    if shows_a_price(text):
        return False
    for img in BeautifulSoup(html, "html.parser").find_all(["img", "source"]):
        if not isinstance(img, Tag):
            continue
        hints = " ".join(str(img.get(a) or "") for a in ("alt", "src", "srcset", "title", "class"))
        if _PRICE_HINT.search(hints):
            return True
    return False


def amount_and_currency(value_text: str) -> tuple[str | None, str | None]:
    """The amount and currency exactly as the value shows them, such as ("39", "€"): never converted."""
    price = Price.fromstring(value_text)
    if price.amount is None:
        return None, None
    return str(price.amount), price.currency
