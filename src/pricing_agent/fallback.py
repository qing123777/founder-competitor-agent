"""Provider fallback: the record of each switch between providers, and keeping keys out of what is shown."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass

log = logging.getLogger(__name__)

NONE_LEFT = "none left"


@dataclass(frozen=True)
class ProviderSwitch:
    """One move to the next provider in a chain. `to_provider` is NONE_LEFT when the chain ran out."""

    kind: str  # "llm", "search" or "fetch"
    from_provider: str
    to_provider: str
    reason: str


def redact(text: str, secrets: Iterable[str | None]) -> str:
    """Replace every known key in `text`, so a provider echoing a key back never reaches a visitor."""
    for secret in secrets:
        if secret and len(secret) >= 4:
            text = text.replace(secret, "[key removed]")
    return text


def log_switch(switch: ProviderSwitch) -> ProviderSwitch:
    """Every switch goes to the server log, for the AI Disclosure and for debugging."""
    log.warning(
        "%s provider switch: %s -> %s (%s)",
        switch.kind,
        switch.from_provider,
        switch.to_provider,
        switch.reason,
    )
    return switch
