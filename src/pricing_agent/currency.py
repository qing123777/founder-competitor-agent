"""Unit prices and ranges in another currency (spec #21, ticket #26).

Conversion happens only when the founder reads unit prices in a chosen currency; the evidence matrix keeps
prices as the pages show them. Rates are the European Central Bank's reference rates through Frankfurter
(`api.frankfurter.dev`, free, no key), for the day the run was made (Frankfurter gives the last published
day on or before it). They are fetched once per run and stored with it, so a reload shows the same figures.
When the service fails, or a price's currency cannot be converted, the figure stays in its own currency with
a note.
"""

from __future__ import annotations

import json
import logging
import re
import time
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from pricing_agent import usage
from pricing_agent.db import Database
from pricing_agent.numbers import significant
from pricing_agent.unit_prices import market_ranges

log = logging.getLogger(__name__)

FRANKFURTER_ENDPOINT = "https://api.frankfurter.dev/v1"  # GET <endpoint>/<YYYY-MM-DD>?base=EUR
SOURCE = "Frankfurter (European Central Bank reference rates)"
BASE = "EUR"  # Frankfurter's base; every other rate is worked out from it
RETRY_AFTER = 600  # seconds: after a failed fetch, a run's reads show the warning at once until then

SCHEMA = """
CREATE TABLE IF NOT EXISTS run_rates (
    run_id UUID PRIMARY KEY REFERENCES runs (id) ON DELETE CASCADE,
    rate_date DATE NOT NULL,  -- the reference day Frankfurter gave
    rates JSONB NOT NULL,  -- code -> units of that currency for 1 EUR
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

# The currency as the page shows it, such as "$" or "€", to its ISO code: the one map for the whole agent
# (the label rules use it too). "$" is read as US dollars; a page in another dollar normally writes its code.
# One map from a currency sign to its code, for reading pages and for the no-price check (`no_price.py`).
SYMBOLS = {
    "$": "USD", "US$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR", "RM": "MYR",
    "₩": "KRW", "₱": "PHP", "₪": "ILS", "฿": "THB", "₺": "TRY",
}  # fmt: skip
_CODE = re.compile(r"^[A-Z]{3}$")

# The currencies the European Central Bank publishes a reference rate for, offered in the dropdown. A code
# missing from the day's rates is still refused when converting.
CURRENCIES = tuple(
    "AUD BGN BRL CAD CHF CNY CZK DKK EUR GBP HKD HUF IDR ILS INR "
    "ISK JPY KRW MXN MYR NOK NZD PHP PLN RON SEK SGD THB TRY USD ZAR".split()
)

RATES_FAILED = "Exchange rates could not be fetched, so prices stay in the currency the pages show."
NOT_CONVERTED = "Not converted: its currency is {currency}, which has no reference rate."


class UnknownCurrency(Exception):
    """The founder asked for a currency with no reference rate."""


def code_of(currency: Any) -> str | None:
    """The ISO code of a currency as a page shows it, or None when there is none to read."""
    upper = str(currency or "").strip().upper()
    if upper in SYMBOLS:
        return SYMBOLS[upper]
    return upper if _CODE.match(upper) else None


class Rates:
    """The stored rates of one run, fetched from Frankfurter the first time they are needed."""

    def __init__(self, db: Database, url: str | None) -> None:
        self.db = db
        self.url = url
        # run id -> when its fetch failed. Kept in memory, not stored: the service may be back later.
        self._failed: dict[str, float] = {}

    def init_schema(self) -> None:
        with self.db.connect() as conn:
            conn.execute(SCHEMA)

    def for_run(self, run_id: str) -> tuple[str, dict[str, Decimal]] | None:
        """(reference day, code -> rate for 1 EUR), or None when the service fails or is off."""
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT rate_date, rates FROM run_rates WHERE run_id = %s", (run_id,)
            ).fetchone()
            made = conn.execute(
                "SELECT created_at::date AS day FROM runs WHERE id = %s", (run_id,)
            ).fetchone()
        if row is None:
            failed = self._failed.get(run_id)
            if failed is not None and time.monotonic() - failed < RETRY_AFTER:
                return None
            if self.url:  # every call, the "latest" one too
                usage.RunUsage(self.db, run_id).add(usage.SERVICE, usage.RATES)
            fetched = self._fetch(made["day"].isoformat() if made else "latest")
            if fetched is None:
                self._failed[run_id] = time.monotonic()
                return None
            self._failed.pop(run_id, None)
            day, rates = fetched
            with self.db.connect() as conn:
                # Two first reads at once: the no-op update makes RETURNING give the stored row.
                row = conn.execute(
                    """INSERT INTO run_rates (run_id, rate_date, rates) VALUES (%s, %s, %s)
                       ON CONFLICT (run_id) DO UPDATE SET run_id = EXCLUDED.run_id
                       RETURNING rate_date, rates""",
                    (run_id, day, json.dumps({k: str(v) for k, v in rates.items()})),
                ).fetchone()
            assert row is not None
        return row["rate_date"].isoformat(), {k: Decimal(v) for k, v in row["rates"].items()}

    def _fetch(self, day: str) -> tuple[str, dict[str, Decimal]] | None:
        """The rates for `day` (the last published day on or before it)."""
        if not self.url:
            return None
        try:
            res = httpx.get(f"{self.url}/{day}", params={"base": BASE}, timeout=10)
            res.raise_for_status()
            body = res.json()
            rates = {str(k).upper(): Decimal(str(v)) for k, v in body["rates"].items()}
            day = str(body["date"])
        except (httpx.HTTPError, ValueError, KeyError, TypeError, InvalidOperation) as exc:
            log.warning("exchange rates could not be fetched: %s", exc)
            return None
        rates[BASE] = Decimal(1)
        return day, rates


def _text(value: Decimal) -> str:
    """The figure to `numbers.SIGNIFICANT` digits, in plain notation."""
    return f"{significant(value):f}"


def convert(
    groups: list[dict[str, Any]], target: str | None, rates: tuple[str, dict[str, Decimal]] | None
) -> dict[str, Any]:
    """Unit prices and their ranges in `target`, with the rates used, their day and their source. With no
    target they stay as the pages show them. A target with no reference rate is refused."""
    if target is None:
        return {"unit_prices": groups, "ranges": market_ranges(groups), "currency": None}
    target = target.upper()
    if rates is None:
        if target not in CURRENCIES:
            raise UnknownCurrency
        failed = {"code": target, "date": None, "source": SOURCE, "rates": {}, "note": RATES_FAILED}
        return {"unit_prices": groups, "ranges": market_ranges(groups), "currency": failed}
    day, table = rates
    if target not in table:
        raise UnknownCurrency
    used: dict[str, str] = {}
    out_groups = []
    for group in groups:
        prices = []
        for p in group["prices"]:
            source = code_of(p["currency"])
            if p["unknown"] or source == target:
                prices.append({**p, "currency": target if source == target else p["currency"]})
                continue
            if source is None or source not in table:
                prices.append({**p, "note": NOT_CONVERTED.format(currency=p["currency"] or "not stated")})
                continue
            rate = table[target] / table[source]
            used[source] = _text(rate)
            prices.append(
                {
                    **p,
                    "currency": target,
                    "low": _text(Decimal(p["low"]) * rate),
                    "high": _text(Decimal(p["high"]) * rate),
                    "original": {"currency": p["currency"], "low": p["low"], "high": p["high"]},
                }
            )
        out_groups.append({**group, "prices": prices})
    shown = {"code": target, "date": day, "source": SOURCE, "rates": used, "note": None}
    return {"unit_prices": out_groups, "ranges": market_ranges(out_groups), "currency": shown}


def converted_figure(price: dict[str, Any]) -> str | None:
    """A unit price `convert` turned into the founder's currency, as text such as "EUR 0.0466667" (a range
    as "EUR 0.1 to 0.2"); None when it was not converted."""
    if not price.get("original"):
        return None
    figure = price["low"] if price["low"] == price["high"] else f"{price['low']} to {price['high']}"
    return f"{price['currency']} {figure}"
