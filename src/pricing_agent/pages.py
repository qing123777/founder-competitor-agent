"""Saved pages: clean fetched HTML to Markdown (tables kept, images dropped), number its sentences for the
main agent and copy a claim's quote from them, check a quote is on it, and read what the label rules need
from a page: its date, and whether it shows a price at all."""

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
    # A declarative shadow root is shown by the browser: keep its text. Gorgias's plan prices are in one
    # (evaluation 2026-12-18). Any other template is not shown, so it is dropped below.
    for tag in soup.find_all("template", attrs={"shadowrootmode": True}):
        tag.unwrap()
    for tag in soup.find_all("template", attrs={"shadowroot": True}):  # the older name of the attribute
        tag.unwrap()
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


# A sentence ends at . ! or ? followed by a space, so "$49.00" stays whole. An abbreviation such as "e.g. "
# also ends one: the agent then names one more sentence, which costs nothing.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_TABLE_RULE = re.compile(r"^\|?[\s:|-]+\|?$")  # a Markdown table's header rule, such as | --- | --- |
MAX_QUOTE_SENTENCES = 5  # the NLI model reads the quote and the claim within 512 tokens


class NoSuchSentences(ValueError):
    """The sentence numbers a claim names are not a run of sentences on its page."""


def sentences(text: str) -> list[tuple[int, int]]:
    """Where each sentence of the saved page text starts and ends. Each line is split on its own, so a
    heading, a list item or a table row is never joined to the next; a table row stays one sentence."""
    spans: list[tuple[int, int]] = []
    start = 0
    for line in text.split("\n"):
        end = start + len(line)
        if line.strip() and not _TABLE_RULE.match(line.strip()):
            at = start
            for gap in _SENTENCE_END.finditer(line):
                spans.append((at, start + gap.start()))
                at = start + gap.end()
            if at < end:
                spans.append((at, end))
        start = end + 1
    return spans


def numbered(text: str) -> str:
    """The saved page as the main agent reads it: one sentence per line, numbered, as `[3] ...`."""
    return "\n".join(f"[{n}] {text[a:b]}" for n, (a, b) in enumerate(sentences(text), 1))


# What the agent is shown of one page, at most: about 3,000 tokens. Groq's free tier caps a model at 8,000
# tokens per minute, and one request also carries the prompt, the tools and the conversation so far (#36).
PAGE_CHARS = 12_000
_MARK = 40  # the most a "... (N sentences left out)" line takes, with its line break
_AROUND = 2  # sentences kept before and after each one that states a price: the plan name, the unit
_PRICE_WORDS = re.compile(
    r"pric|plan|tier|free|trial|month|year|annual|seat|user|per |billed|contact sales|enterprise|includ",
    re.IGNORECASE,
)


def excerpt(text: str, limit: int = PAGE_CHARS) -> str:
    """The saved page as the main agent reads it, numbered like `numbered`, cut to fit `limit` characters
    when it is longer. The cut keeps headings, every sentence that states an amount of money and its
    neighbours, then sentences with pricing words, in page order; each keeps its own number, so a claim
    cites it as usual. A line marks each run of sentences left out."""
    lines = numbered(text).split("\n")
    if len("\n".join(lines)) <= limit:
        return "\n".join(lines)
    body = [line.split("] ", 1)[1] if "] " in line else line for line in lines]
    keep: set[int] = set()
    size = _MARK  # room for the marker after the last kept line

    def add(indexes: list[int]) -> None:
        nonlocal size
        for i in indexes:
            cost = len(lines[i]) + 1 + _MARK  # the line, and at most one marker before it
            if i not in keep and size + cost <= limit:
                keep.add(i)
                size += cost

    money = [i for i, b in enumerate(body) if _MONEY.search(b)]
    add([j for i in money for j in range(max(0, i - _AROUND), min(len(lines), i + _AROUND + 1))])
    add([i for i, b in enumerate(body) if b.startswith("#")])
    add([i for i, b in enumerate(body) if _PRICE_WORDS.search(b)])
    out: list[str] = []
    gap = 0
    for i, line in enumerate(lines):
        if i in keep:
            if gap:
                out.append(f"... ({gap} sentences left out)")
                gap = 0
            out.append(line)
        else:
            gap += 1
    if gap:
        out.append(f"... ({gap} sentences left out)")
    return "\n".join(out)


def quote_from(text: str, numbers: object) -> str:
    """The quote a claim's sentence numbers name, copied word for word from the saved page text, from the
    first sentence to the last. Raises NoSuchSentences, with the reason for the main agent."""
    spans = sentences(text)
    if isinstance(numbers, int) and not isinstance(numbers, bool):
        numbers = [numbers]
    if not isinstance(numbers, list) or not numbers:
        raise NoSuchSentences("Give the numbers of the sentences that state the value, such as [3].")
    if not all(isinstance(n, int) and not isinstance(n, bool) for n in numbers):
        raise NoSuchSentences("Sentence numbers must be whole numbers, such as [3, 4].")
    picked = sorted(set(numbers))
    missing = [n for n in picked if not 1 <= n <= len(spans)]
    if missing:
        raise NoSuchSentences(
            f"Sentence {', '.join(map(str, missing))} is not on that page, which has sentences 1 to "
            f"{len(spans)}."
        )
    if picked[-1] - picked[0] + 1 != len(picked):
        raise NoSuchSentences("Give sentences next to each other, such as [3, 4], or record two claims.")
    if len(picked) > MAX_QUOTE_SENTENCES:
        raise NoSuchSentences(f"Give at most {MAX_QUOTE_SENTENCES} sentences, those that state the value.")
    return text[spans[picked[0] - 1][0] : spans[picked[-1] - 1][1]]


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


_ENABLE_JAVASCRIPT = re.compile(r"\bjavascript\b", re.IGNORECASE)
_SHELL_WORDS = 40


def needs_javascript(text: str, html: str = "") -> bool:
    """True when the page text has nothing of the page's own, because JavaScript draws it and we never run
    it: no text at all, or a short shell (a menu, a footer) that asks for JavaScript and states no amount.
    The ask for JavaScript is often in a `<noscript>` tag, which the page text leaves out, so the raw HTML's
    `<noscript>` tags are read too."""
    if not text.strip():
        return True
    noscript = " ".join(tag.get_text(" ") for tag in BeautifulSoup(html, "html.parser").find_all("noscript"))
    asks_for_javascript = bool(_ENABLE_JAVASCRIPT.search(text) or _ENABLE_JAVASCRIPT.search(noscript))
    return len(text.split()) < _SHELL_WORDS and asks_for_javascript and not shows_a_price(text)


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


FREE = re.compile(r"\bfree\b", re.IGNORECASE)
TRIAL = re.compile(r"\btrial\b", re.IGNORECASE)


def price_amount_and_currency(value_text: str) -> tuple[str | None, str | None]:
    """A price claim's amount and currency, as `amount_and_currency` reads them, with free plans and trials
    read right: a free trial is no price ("14-day free trial" is not 14), and a free plan is 0 even when its
    limits follow ("Free for up to 3 users" is not 3). A figure with a currency is a price as written."""
    amount, currency = amount_and_currency(value_text)
    if currency is not None:
        return amount, currency
    if TRIAL.search(value_text):
        return None, None
    if FREE.search(value_text):
        return "0", None
    return amount, currency


def amount_and_currency(value_text: str) -> tuple[str | None, str | None]:
    """The amount and currency exactly as the value shows them, such as ("39", "€"): never converted."""
    price = Price.fromstring(value_text)
    if price.amount is None:
        return None, None
    return str(price.amount), price.currency
