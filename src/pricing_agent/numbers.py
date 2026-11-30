"""Reading numbers out of text, the same way everywhere: the support check (`evaluator.py`) and the no-price
rule (`no_price.py`) both use it, so "49,99" and "1,299" mean the same in both."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

NUMBER = r"\d+(?:[.,]\d+)*"
"""One number as written: digits with dots or commas inside, such as 1,200.00 or 49,99."""

_NUMBER = re.compile(NUMBER)
_THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
_DECIMAL_COMMA = re.compile(r"\d+,\d{1,2}")


def parse_number(raw: str) -> Decimal | None:
    """One number as written, or None. A comma before three digits groups thousands ("1,299" is 1299); a
    comma before one or two digits is a decimal comma ("49,99" is 49.99)."""
    if _THOUSANDS.fullmatch(raw):
        raw = raw.replace(",", "")
    elif _DECIMAL_COMMA.fullmatch(raw):
        raw = raw.replace(",", ".")
    try:
        return Decimal(raw).normalize()
    except InvalidOperation:
        return None


def numbers_in(text: str) -> set[Decimal]:
    """Every number in the text, so "$1,200.00" and "1200" are the same."""
    return {n for raw in _NUMBER.findall(text) if (n := parse_number(raw)) is not None}


SIGNIFICANT = 6  # digits kept in a figure code works out: a price per token stays far below a cent


def significant(value: Decimal) -> Decimal:
    """`value` to SIGNIFICANT digits, never to a fixed number of decimals."""
    if not value:
        return Decimal(0)
    return value.quantize(Decimal(1).scaleb(value.adjusted() - SIGNIFICANT + 1)).normalize()
