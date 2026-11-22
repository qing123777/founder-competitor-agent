"""The evaluator agent's support check: code confirms the quote is on the saved page, then the NLI provider
confirms the quote supports the claim. Code, not the model, decides the outcome."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from pricing_agent.pages import quote_on_page
from pricing_agent.providers import NLI

QUOTE_MISSING = "Quote not found on the saved page"
NOT_SUPPORTED = "Source does not support the claim"
OFFICIAL_PAGE = "Official pricing page"

# Chosen by the user on 2026-11-22, not measured yet: tune it on the golden set (#15).
SUPPORT_THRESHOLD = 0.8


@dataclass(frozen=True)
class SupportCheck:
    quote_found: bool
    numbers_match: bool | None = None
    nli_score: float | None = None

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


_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[Decimal]:
    """Every number in the text, so "$1,200.00" and "1200" are the same."""
    found = set()
    for raw in _NUMBER.findall(text):
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", raw):
            raw = raw.replace(",", "")
        elif "," in raw and "." not in raw and re.fullmatch(r"\d+,\d{1,2}", raw):
            raw = raw.replace(",", ".")  # decimal comma, as in "49,99 €"
        try:
            found.add(Decimal(raw).normalize())
        except InvalidOperation:
            continue
    return found


def numbers_match(claim: dict[str, Any], quote: str) -> bool:
    """True when every number the claim states also appears in the quote. NLI models are weak on numbers, so
    code checks them: a quote saying "$49" never supports a claim of "$39"."""
    claimed = _numbers(str(claim.get("value_text", "")))
    if isinstance(claim.get("amount"), int | float):
        claimed.add(Decimal(str(claim["amount"])).normalize())
    return claimed <= _numbers(quote)


def support_check(claim: dict[str, Any], page_text: str, nli: NLI) -> tuple[SupportCheck, str, str]:
    """Check one claim against its saved page. Returns the check, the label and the reason."""
    quote = str(claim.get("quote", ""))
    if not quote_on_page(quote, page_text):
        return SupportCheck(quote_found=False), "unknown", QUOTE_MISSING
    same_numbers = numbers_match(claim, quote)
    score = nli.entailment(quote, claim_statement(claim))
    check = SupportCheck(quote_found=True, numbers_match=same_numbers, nli_score=round(score, 4))
    if not same_numbers or score < SUPPORT_THRESHOLD:
        return check, "unknown", NOT_SUPPORTED
    return check, "verified", OFFICIAL_PAGE
