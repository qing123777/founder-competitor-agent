"""Label rules and the honest source fallback table (`docs/features.md`), applied by code, never by a model.

Two steps. `label_claim` labels one claim as soon as its support check is done, from its own source alone.
`settle` runs once the run's claims are all checked and applies the rules that compare claims: a newer
official page replaces an older one (outdated), official pages that disagree with no way to tell which is
newer (conflicting; values from one page are tiers, never a conflict), an official value beats a differing
third-party figure, and third-party figures alone never settle a price (every one is listed).
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from urllib.parse import urlparse

from pricing_agent.currency import code_of
from pricing_agent.numbers import numbers_in
from pricing_agent.providers import wayback_day

OFFICIAL_PAGE = "Official pricing page"
COMPANY_ONLY = "Only the company says it"
CONTACT_SALES = "Contact sales: the page shows no price"
IMAGE_ONLY = "Price shown only as an image"

ARCHIVE_HOSTS = ("web.archive.org", "archive.org")

_CONTACT_WORDS = re.compile(
    r"\b(contact (?:us|sales|our sales team)|talk to (?:sales|us|an expert)|custom pricing|"
    r"custom quote|request a (?:quote|demo)|get a quote|let'?s talk|book a demo)\b",
    re.IGNORECASE,
)


def asks_to_contact_sales(text: str) -> bool:
    return bool(_CONTACT_WORDS.search(text))


def is_contact_sales(kind: str, value_text: str, quote: str) -> bool:
    """A price the page does not give: the quote sends the visitor to sales and states no number. Then any
    number the model put in the value is a guess, and is never kept."""
    if kind != "price":
        return False
    if asks_to_contact_sales(quote) and not numbers_in(quote):
        return True
    return asks_to_contact_sales(value_text) and not numbers_in(value_text)


def host_of(url: str) -> str:
    return (urlparse(url).hostname or url).removeprefix("www.")


# Hosts that many companies share, so a page there is no one company's own.
SHARED_HOSTS = frozenset(
    {
        "github.io",
        "notion.site",
        "webflow.io",
        "vercel.app",
        "netlify.app",
        "pages.dev",
        "framer.website",
        "wixsite.com",
        "carrd.co",
        "herokuapp.com",
        "onrender.com",
        "substack.com",
        "medium.com",
    }
)
_SECOND_LEVEL = frozenset({"co", "com", "net", "org", "ac", "gov", "edu"})


def _owned(host: str) -> bool:
    """Whether a host can belong to one company: not a shared host and not a public suffix like `co.uk`."""
    labels = host.split(".")
    if len(labels) < 2 or host in SHARED_HOSTS:
        return False
    return not (len(labels) == 2 and labels[0] in _SECOND_LEVEL and len(labels[1]) == 2)


def source_type_for(url: str, competitor_url: str) -> str:
    """Official when the page is on the competitor's own site, or on the site above it (search may find
    `help.laxis.com` first; `laxis.com` is the same company); archived copy when it is a web archive's copy
    of such a page; third-party otherwise."""
    site = host_of(competitor_url)

    def on_site(host: str) -> bool:
        return host == site or host.endswith("." + site) or (site.endswith("." + host) and _owned(host))

    host = host_of(url)
    if host in ARCHIVE_HOSTS:
        original = archived_original(url)
        return "archived copy" if original and on_site(host_of(original)) else "third-party"
    return "official" if on_site(host) else "third-party"


_WAYBACK_PATH = re.compile(r"^/web/(\d{8,14})[a-z_]*/(.+)$")


def archived_original(url: str) -> str | None:
    """The page a Wayback Machine copy is of, from its address."""
    match = _WAYBACK_PATH.match(urlparse(url).path)
    return match.group(2) if match else None


def archived_date(url: str) -> date | None:
    """The day a Wayback Machine copy was taken, from its address."""
    match = _WAYBACK_PATH.match(urlparse(url).path)
    if not match:
        return None
    stamp = match.group(1)
    try:
        return wayback_day(stamp)
    except ValueError:
        return None


@dataclass(frozen=True)
class Evidence:
    """One claim with what the label rules need to know about it and its source."""

    id: int
    company: str
    kind: str
    plan: str
    value_text: str
    amount: Decimal | None
    currency: str | None
    billing: str | None
    unit: str | None
    supported: bool  # the evaluator agent's support check passed
    label: str
    reason: str
    source_type: str
    source_url: str
    source_date: date | None
    inclusion: str | None = None  # for an included claim: usage, free quota or seats (ticket #7)


@dataclass(frozen=True)
class Label:
    label: str
    reason: str
    replaced_by: int | None = None

    def as_pair(self) -> tuple[str, str]:
        return self.label, self.reason


def _day(d: date | None) -> str:
    return d.isoformat() if d else "no date"


def _where(c: Evidence) -> str:
    """Where a figure comes from: host and path for an official page (a site has several), host otherwise."""
    if c.source_type == "official":
        path = urlparse(c.source_url).path.rstrip("/")
        return host_of(c.source_url) + path
    return host_of(c.source_url)


def _figure(c: Evidence) -> str:
    return f"{c.value_text} ({_where(c)}, {_day(c.source_date)})"


def label_claim(
    *, kind: str, value_text: str, source_type: str, source_url: str, source_date: date | None
) -> Label:
    """The label of one claim whose support check passed, from its own source alone."""
    if source_type == "archived copy":
        return Label("unknown", f"Only an archived copy: {value_text} ({_day(source_date)})")
    if source_type == "third-party":
        return Label(
            "unknown", f"Third-party only: {value_text} ({host_of(source_url)}, {_day(source_date)})"
        )
    if kind == "basic":
        return Label("company-claimed", COMPANY_ONLY)
    return Label("verified", OFFICIAL_PAGE)


def _fact(c: Evidence) -> tuple[str, ...]:
    """Company, kind and plan ("Pro plan" and "Pro" are one plan). A price's unit is not part of it, since
    models name units loosely; an included amount's unit and inclusion are, so a free quota is never compared
    with a paid plan's usage."""
    unit = (c.unit or "").casefold().strip().removeprefix("per ").rstrip("s") if c.kind == "included" else ""
    inclusion = (c.inclusion or "") if c.kind == "included" else ""
    plan = c.plan.casefold().strip().removesuffix(" plan").strip()
    return (c.company.casefold().strip(), c.kind, plan, unit, inclusion)


def _group(claims: Iterable[Evidence]) -> list[list[Evidence]]:
    """Claims about the same fact. Billing splits them, so a monthly and an annual price are two claims,
    never a conflict; a claim that names no billing joins its plan's claims when they name only one."""
    by_fact: dict[tuple[str, ...], list[Evidence]] = defaultdict(list)
    for c in claims:
        by_fact[_fact(c)].append(c)
    groups: list[list[Evidence]] = []
    for same in by_fact.values():
        billings = {(c.billing or "").casefold() for c in same} - {""}
        if len(billings) <= 1:
            groups.append(same)
            continue
        by_billing: dict[str, list[Evidence]] = defaultdict(list)
        for c in same:
            by_billing[(c.billing or "").casefold()].append(c)
        groups.extend(by_billing.values())
    return groups


def _currency(c: Evidence) -> str | None:
    """The claim's currency as an ISO code ("$" is USD), or as the page wrote it when it has no code."""
    if not c.currency:
        return None
    return code_of(c.currency) or c.currency.casefold().strip()


def _same_value(a: Evidence, b: Evidence) -> bool:
    """Same amount, and the same currency when both show one ("$" and "USD" are the same)."""
    if a.amount != b.amount:
        return False
    ca, cb = _currency(a), _currency(b)
    return ca is None or cb is None or ca == cb


def _distinct(claims: Iterable[Evidence]) -> list[Evidence]:
    """One claim per value, in order."""
    out: list[Evidence] = []
    for c in claims:
        if not any(_same_value(c, seen) for seen in out):
            out.append(c)
    return out


def _pages(claims: Sequence[Evidence]) -> list[list[Evidence]]:
    """The claims of each page, in order. Values from one page never conflict with each other: they are
    tiers or variants of the fact, such as a fee per asset band (ADR 0009)."""
    by_page: dict[tuple[str, date | None], list[Evidence]] = defaultdict(list)
    for c in claims:
        by_page[(c.source_url, c.source_date)].append(c)
    return list(by_page.values())


def _same_values(a: Sequence[Evidence], b: Sequence[Evidence]) -> bool:
    """Two pages show the same values, each one in the other."""
    return all(any(_same_value(x, y) for y in b) for x in a) and all(
        any(_same_value(y, x) for x in a) for y in b
    )


def _newest(official: Sequence[Evidence]) -> list[Evidence] | None:
    """The values that replace the others (one per value, from the newest page), or None when pages
    disagree and no date tells which is newer: two pages with the same date, or an undated page that differs
    from the newest dated one. Pages are compared by all the values each shows."""
    pages = _pages(official)
    if all(_same_values(p, pages[0]) for p in pages):
        return _distinct(official)
    dated = [p for p in pages if p[0].source_date]
    if not dated:
        return None
    latest = max(p[0].source_date for p in dated if p[0].source_date)
    top = [p for p in dated if p[0].source_date == latest]
    if not all(_same_values(p, top[0]) for p in top):
        return None
    undated = [p for p in pages if p[0].source_date is None]
    return _distinct(top[0]) if all(_same_values(p, top[0]) for p in undated) else None


def _any_same(c: Evidence, values: Sequence[Evidence]) -> bool:
    return any(_same_value(c, v) for v in values)


def _figures(values: Sequence[Evidence]) -> str:
    return "; ".join(_figure(v) for v in values)


def _texts(values: Sequence[Evidence]) -> str:
    return "; ".join(v.value_text for v in values)


def settle(claims: Sequence[Evidence], official_failure: str | None = None) -> dict[int, Label]:
    """The final label of every claim of a run, comparing claims about the same fact.

    `official_failure` is why the competitor's own page could not be read, when the run fell back to an
    archived copy; it is put in front of the reasons of claims taken from that copy."""
    out = {c.id: Label(c.label, c.reason) for c in claims}
    if official_failure:
        for c in claims:
            if c.source_type == "archived copy" and c.supported and c.reason:
                out[c.id] = Label(c.label, f"{official_failure}; {c.reason[0].lower()}{c.reason[1:]}")

    groups = _group(
        c for c in claims if c.supported and c.amount is not None and c.kind in ("price", "included")
    )
    for group in groups:
        official = [c for c in group if c.source_type == "official"]
        archived = [c for c in group if c.source_type == "archived copy"]
        third = [c for c in group if c.source_type == "third-party"]
        if official:
            newest = _newest(official)
            if newest is None:
                values = _figures(_distinct(official))
                for c in official:
                    out[c.id] = Label("conflicting", f"Official pages disagree: {values}")
            else:
                for c in official:
                    if not _any_same(c, newest):
                        out[c.id] = Label(
                            "outdated", f"Replaced by a newer official page: {_figures(newest)}", newest[0].id
                        )
            current = newest or official[:1]
            for c in archived:
                if newest is not None and _any_same(c, newest):
                    out[c.id] = Label(
                        "unknown", f"Archived copy ({_day(c.source_date)}); the official page says the same"
                    )
                else:
                    out[c.id] = Label(
                        "outdated",
                        f"Archived copy ({_day(c.source_date)}); the official page now says "
                        f"{_texts(current)}",
                        current[0].id,
                    )
            for c in third:
                if newest is None:
                    note = "official pages disagree"
                elif _any_same(c, newest):
                    note = "the official page says the same"
                else:
                    note = f"the official page says {_texts(newest)}"
                out[c.id] = Label(
                    "unknown", f"Third-party figure ({_where(c)}, {_day(c.source_date)}); {note}"
                )
        elif third:
            figures = "; ".join(_figure(c) for c in third)
            for c in third:
                out[c.id] = Label("unknown", f"Third-party only: {figures}")

    _add_hints_to_unknown_official_prices(claims, groups, out)
    return out


def _add_hints_to_unknown_official_prices(
    claims: Sequence[Evidence], groups: list[list[Evidence]], out: dict[int, Label]
) -> None:
    """An official price the page does not give (contact sales, an image) shows the third-party figures found
    for the same plan, as a hint that does not settle it (an unknown shows any third-party figure found)."""
    for c in claims:
        if c.source_type != "official" or c.kind != "price" or not c.plan:
            continue
        if not c.reason.startswith((CONTACT_SALES, IMAGE_ONLY)):
            continue
        hints = [
            t
            for group in groups
            if _fact(group[0])[:3] == _fact(c)[:3] and not any(g.source_type == "official" for g in group)
            for t in group
            if t.source_type == "third-party"
        ]
        if hints:
            out[c.id] = replace(
                out[c.id], reason=f"{out[c.id].reason}; third-party only: {'; '.join(map(_figure, hints))}"
            )
