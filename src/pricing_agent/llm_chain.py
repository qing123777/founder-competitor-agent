"""LLM fallback chain, run by Hermes' own `fallback_model` list. This module turns our provider list into
Hermes entries, and Hermes' switch notices back into switch records with no key in them."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Sequence
from typing import Any

from pricing_agent.fallback import NONE_LEFT, ProviderSwitch, log_switch, redact
from pricing_agent.providers import LLMConfig

log = logging.getLogger(__name__)

SwitchSink = Callable[[ProviderSwitch], None]

# Hermes' notice: "Model fallback: <old> via <p> could not respond (<reason>); using <new> via <p>."
_NOTICE_REASON = re.compile(r"could not respond \((?P<reason>.*)\); using (?P<model>\S+) via ", re.DOTALL)


class LLMChain:
    def __init__(
        self, first: LLMConfig, fallbacks: Sequence[LLMConfig], on_switch: SwitchSink | None
    ) -> None:
        self.links = [first, *fallbacks]
        self.current = 0
        self.on_switch = on_switch
        self._keys = [link.api_key for link in self.links]

    def hermes_fallbacks(self) -> list[dict[str, str]]:
        return [
            {"provider": "custom", "model": link.model, "base_url": link.base_url, "api_key": link.api_key}
            for link in self.links[1:]
        ]

    def _switch(self, to_provider: str, reason: str) -> None:
        switch = log_switch(
            ProviderSwitch("llm", self.links[self.current].name, to_provider, redact(reason, self._keys))
        )
        if self.on_switch:
            self.on_switch(switch)

    def on_status(self, kind: str, message: Any, **_: Any) -> None:
        """Hermes' status callback. A `fallback` notice means it moved to the next link in our order."""
        if kind != "fallback" or self.current + 1 >= len(self.links):
            return
        found = _NOTICE_REASON.search(str(message))
        # Hermes may skip a link it cannot use, so find the link by the model it names.
        target = next(
            (
                i
                for i in range(self.current + 1, len(self.links))
                if found and self.links[i].model == found.group("model")
            ),
            self.current + 1,
        )
        self._switch(self.links[target].name, found.group("reason") if found else "provider failure")
        self.current = target

    def failure(self, result: dict[str, Any]) -> str | None:
        """None when the conversation ended normally; else the key-free error, after the last switch."""
        if not result.get("failed"):
            return None
        error = redact(str(result.get("error") or "provider failure"), self._keys)
        log.error("every LLM provider failed: %s", error)
        self._switch(NONE_LEFT, error[:300])
        return error
