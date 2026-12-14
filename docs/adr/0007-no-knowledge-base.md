---
status: accepted
---

# Competitors come from web search only; no knowledge base

Until 2026-12-14 the app had a knowledge base: a fixed directory of AI agent companies (`data/knowledge_base/seed.json`), shown on a Company directory page and read by the agent through `search_knowledge_base`. On 2026-12-14 the owner decided to remove it, with its page, `GET /api/companies`, its seed scripts and its 20-row human audit.

The competitor proposal now finds candidates only by web search. A candidate is kept only when web search returned its site or pricing page in that proposal. The model still gives tags (`does`, `customer`, `pricing_unit`) for the product and each candidate, and code still ranks by shared tags and requires a shared `does` tag. The tags are the model's unchecked reading, and the UI says so.

Runs saved before the change may still show a competitor's origin as "knowledge base".
