"""The evaluator agent's support check: code confirms the quote is on the saved page, then either code finds
the claim's value word for word in the quote, or the NLI provider confirms the quote supports the claim.
Code, not the model, decides the outcome; the label rules in `labels.py` then turn a passed check into a
label."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any

from pricing_agent import usage
from pricing_agent.labels import CONTACT_SALES, is_contact_sales
from pricing_agent.numbers import numbers_in
from pricing_agent.pages import quote_on_page
from pricing_agent.providers import NLI

# "Free" states a price of 0, but a free trial ("free trial", "free 14-day trial", "free for 14 days")
# does not.
_FREE = re.compile(r"\bfree\b(?!\s+(?:\d+[- ]?days?\s+)?trial\b|\s+for\s+\d+\s+days?\b)", re.IGNORECASE)

QUOTE_MISSING = "Quote not found on the saved page"
NOT_SUPPORTED = "Source does not support the claim"
NO_PRICE_VALUE = "The value states no price"

# A price claim with no amount is still a price when it says the plan is free, custom or a trial.
_PRICE_WORDS = re.compile(r"\b(?:free|custom|trial)\b", re.IGNORECASE)


def states_no_price(claim: dict[str, Any]) -> bool:
    """True for a price claim whose value has no amount and no price word, such as Gorgias's "never priced
    per agent": a sentence about how prices work, not a plan price (evaluation 2026-12-18)."""
    value = str(claim.get("value_text", ""))
    if claim.get("kind") != "price" or claim.get("amount") is not None or numbers_in(value):
        return False
    return not _PRICE_WORDS.search(value)


# Chosen by the user on 2026-11-22, not measured yet: tune it on the golden set (#15).
SUPPORT_THRESHOLD = 0.8


@dataclass(frozen=True)
class SupportCheck:
    quote_found: bool
    numbers_match: bool | None = None
    nli_score: float | None = None
    # The claim's value is written word for word in the quote: no NLI model is needed (decided 2026-12-15).
    value_in_quote: bool | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def claim_statement(claim: dict[str, Any]) -> str:
    """The claim as one sentence for the NLI model. Only the quote is sent with it (512-token limit), so the
    sentence states the value, not the company or plan, which the quote often does not repeat."""
    value = str(claim.get("value_text", "")).strip()
    match claim.get("kind"):
        case "price":
            return f"It costs {value}."
        case "included":
            return f"It includes {value}."
        case _:
            return value


def numbers_match(claim: dict[str, Any], quote: str) -> bool:
    """True when every number the claim states also appears in the quote. NLI models are weak on numbers, so
    code checks them: a quote saying "$49" never supports a claim of "$39"."""
    claimed = numbers_in(str(claim.get("value_text", "")))
    if isinstance(claim.get("amount"), int | float | Decimal):
        claimed.add(Decimal(str(claim["amount"])).normalize())
    found = numbers_in(quote)
    if _FREE.search(quote):
        found.add(Decimal(0))  # "Free" states a price of 0 without the digit, unless it is a trial
    return claimed <= found


def value_in_quote(value: str, quote: str) -> bool:
    """True when the value is written in the quote word for word. The main agent joins parts of a quote with
    "..." ("$13 per user / month ... Billed annually"), so each part is looked for on its own; spaces are
    ignored, as a page's text can lose them between elements ("$0forever")."""
    parts = [p for p in re.split(r"\.{3}|…", value) if p.strip()]
    squeeze = lambda t: re.sub(r"\s+", "", t)  # noqa: E731
    return bool(parts) and all(quote_on_page(squeeze(p), squeeze(quote)) for p in parts)


def support_check(claim: dict[str, Any], page_text: str, nli: NLI) -> tuple[SupportCheck, str | None]:
    """Check one claim against its saved page. Returns the check and why the claim stays unknown, or None
    when the quote supports it. A contact-sales quote supports no price, so it never reaches the NLI model."""
    quote = str(claim.get("quote", ""))
    if not quote_on_page(quote, page_text):
        return SupportCheck(quote_found=False), QUOTE_MISSING
    if is_contact_sales(str(claim.get("kind", "")), str(claim.get("value_text", "")), quote):
        return SupportCheck(quote_found=True), CONTACT_SALES
    same_numbers = numbers_match(claim, quote)
    # A bare price line such as "99€/ month per workspace" gives the NLI model too little to go on, and it
    # scored such lines low even when they were the claim word for word. When code sees the value itself in
    # a quote that is on the page, with the same numbers, the quote supports it.
    if same_numbers and value_in_quote(str(claim.get("value_text", "")), quote):
        check = SupportCheck(quote_found=True, numbers_match=True, value_in_quote=True)
        # The quote says it, but words with no price are no plan price: they never end verified.
        return check, NO_PRICE_VALUE if states_no_price(claim) else None
    usage.count_service(usage.NLI)
    score = nli.entailment(quote, claim_statement(claim))
    check = SupportCheck(quote_found=True, numbers_match=same_numbers, nli_score=round(score, 4))
    if not same_numbers or score < SUPPORT_THRESHOLD:
        return check, NOT_SUPPORTED
    return check, NO_PRICE_VALUE if states_no_price(claim) else None
