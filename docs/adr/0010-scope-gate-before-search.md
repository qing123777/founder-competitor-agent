---
status: accepted
---

# A scope gate stops descriptions that are not AI agent products before any web search

Until 2026-12-15 only the main agent judged scope: it searched the web first, then could mark the product `ai_agent` false. The owner tested an unrelated product and it got through, and every such run spent web searches and model requests.

Decided by the owner on 2026-12-15: one model call runs before the proposal (`scope_gate.py`). It asks whether the description is an AI agent product and expects `{"in_scope": true/false, "reason": ...}`. Outside scope: no web search runs, and the proposal ends with the existing "Outside what I cover" page and a note that echoes the founder's words. Text with no word in it is outside scope without a model call.

The call uses the run's LLM chain in order, through the same pacing transport as the agents, so it waits under the per-minute limit and counts to the run's usage.

When no model gives a clear yes or no (an error, a timeout, a reply with no JSON), the gate fails open: the search runs, and the main agent's `ai_agent` check still applies. A broken gate must never block a founder.

What this does not prove: that the model's reading is right. Borderline products are told "in scope when plausible", so a wrong "no" should be rare, but it is not measured.
