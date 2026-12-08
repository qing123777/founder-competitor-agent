"""Review cards (spec #21, ticket #25): one card for each fact that official pages disagree on.

Claims labelled `conflicting` about the same fact make one card, with one side per source. The fact is the
one the label rules compared (`labels.settle`): those claims share their reason, which names every value,
so the cards group them the same way the labels did (a claim with no billing included). The founder's
answer is the source they trust, stored as `founder_pick` on every claim of the card, or None to leave it in
doubt (the default). A pick never changes a label: the
claims stay conflicting, since the agent did not verify the founder's choice.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from pricing_agent.includes import plan_key


class CardClaims(NamedTuple):
    claim_ids: list[int]  # database ids of the card's claims
    source_ids: set[int]  # the sources the founder can pick from


def _fact(claim: dict[str, Any]) -> tuple[Any, ...]:
    return (*plan_key(claim), claim.get("kind"), claim.get("reason") or "")


def cards(claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The run's review cards, in the order of their first claim. A card's id is its first claim's id."""
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for claim in claims:
        if claim.get("label") == "conflicting":
            groups.setdefault(_fact(claim), []).append(claim)
    out: list[dict[str, Any]] = []
    for group in groups.values():
        first = group[0]
        sides: dict[int, dict[str, Any]] = {}
        for c in group:
            side = sides.setdefault(
                c["source"]["id"],
                {
                    "source_id": c["source"]["id"],
                    "claim_ids": [],
                    "value_text": c["value_text"],
                    "quote": c["quote"],
                    "url": c["source"]["url"],
                    "page_date": c["source"]["page_date"],
                    "citation": c["citation"],
                },
            )
            side["claim_ids"].append(c["id"])
        picks = {c.get("founder_pick") for c in group}
        out.append(
            {
                "id": first["id"],
                "company": first["company"],
                "plan": first["plan"],
                "kind": first["kind"],
                "inclusion": first.get("inclusion"),
                "unit": first.get("unit"),
                "sides": list(sides.values()),
                # Leave in doubt unless every claim of the card has the same pick.
                "answer": picks.pop() if len(picks) == 1 else None,
            }
        )
    return out


def card_claims(claims: list[dict[str, Any]], card_id: str) -> CardClaims | None:
    """The card's claims and sources, or None when the run has no such card. Claim ids are "c" and the
    database id, as `runs.get` shows them."""
    for card in cards(claims):
        if card["id"] == card_id:
            ids = [int(i.removeprefix("c")) for side in card["sides"] for i in side["claim_ids"]]
            return CardClaims(ids, {side["source_id"] for side in card["sides"]})
    return None
