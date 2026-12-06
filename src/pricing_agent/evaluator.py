"""The evaluator agent's support check: code confirms the quote is on the saved page, then the NLI provider
confirms the quote supports the claim. Code, not the model, decides the outcome; the label rules in
`labels.py` then turn a passed check into a label."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any

from pricing_agent import usage
from pricing_agent.labels import CONTACT_SALES, is_contact_sales
from pricing_agent.numbers import numbers_in
from pricing_agent.pages import quote_on_page
from pricing_agent.providers import NLI

QUOTE_MISSING = "Quote not found on the saved page"
NOT_SUPPORTED = "Source does not support the claim"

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


def numbers_match(claim: dict[str, Any], quote: str) -> bool:
    """True when every number the claim states also appears in the quote. NLI models are weak on numbers, so
    code checks them: a quote saying "$49" never supports a claim of "$39"."""
    claimed = numbers_in(str(claim.get("value_text", "")))
    if isinstance(claim.get("amount"), int | float | Decimal):
        claimed.add(Decimal(str(claim["amount"])).normalize())
    return claimed <= numbers_in(quote)


def support_check(claim: dict[str, Any], page_text: str, nli: NLI) -> tuple[SupportCheck, str | None]:
    """Check one claim against its saved page. Returns the check and why the claim stays unknown, or None
    when the quote supports it. A contact-sales quote supports no price, so it never reaches the NLI model."""
    quote = str(claim.get("quote", ""))
    if not quote_on_page(quote, page_text):
        return SupportCheck(quote_found=False), QUOTE_MISSING
    if is_contact_sales(str(claim.get("kind", "")), str(claim.get("value_text", "")), quote):
        return SupportCheck(quote_found=True), CONTACT_SALES
    same_numbers = numbers_match(claim, quote)
    usage.count_service(usage.NLI)
    score = nli.entailment(quote, claim_statement(claim))
    check = SupportCheck(quote_found=True, numbers_match=same_numbers, nli_score=round(score, 4))
    if not same_numbers or score < SUPPORT_THRESHOLD:
        return check, NOT_SUPPORTED
    return check, None
