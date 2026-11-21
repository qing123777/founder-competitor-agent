---
status: proposed
---

# Use a scraping API for pages that block bots, and declare it

Many official pricing pages may block agents, which would leave the founder with too many unknowns. So when a plain fetch is blocked by a bot check, the agent retries through ScrapingBee, which sends the request through home and mobile IP addresses with a real browser. This replaces the earlier rule "do not bypass" (decided 2026-11-16, tentative). It is declared in the AI Disclosure Statement and the Responsible AI section, because it gets past site bot checks and may break some sites' terms.

Limits: ScrapingBee is a trial of 1,000 credits, and a stealth request costs about 75, so roughly 13 pages (unverified, from a third-party pricing guide). Judges must be able to test for free, so if the trial runs out or the approach fails during implementation, replace it with a better candidate or drop it. Pages that still block, and pages that need a login, stay unknown with the reason (no paste box, decided 2026-11-21). The agent never logs in.
