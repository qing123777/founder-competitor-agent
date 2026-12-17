---
status: accepted (2026-11-29: Scrapfly is in the runtime chain since #9)
---

# Use a scraping API for pages that block bots, and declare it

Many official pricing pages may block agents, which would leave the founder with too many unknowns. So when a plain fetch is blocked by a bot check, the agent retries through a scraping API, which sends the request through home and mobile IP addresses with a real browser. This replaces the earlier rule "do not bypass" (decided 2026-11-16, tentative). It is declared in the AI Disclosure Statement and the Responsible AI section, because it gets past site bot checks and may break some sites' terms.

The scraping API is Scrapfly (decided 2026-11-22), replacing ScrapingBee. ScrapingBee was a one-off trial of 1,000 credits, about 13 pages, after which it costs money; that breaks the rule in `RULES.md` that every service is free. Scrapfly's free tier is 1,000 credits a month and renews, about 40 bot-protected pages a month (unverified). If its quota runs out, the agent falls back to the next free option or labels the page unknown.

Amended 2026-12-17: a reviewed site-terms restriction is checked before fixture access, HTTP, `robots.txt`,
Scrapfly or archive fallback. A matching product remains visible with its original link, an apology and the
reason, but cannot be confirmed for automated processing. The explicit registry in
`src/pricing_agent/access_policy.py` currently covers Callin.io, Chatfuel and Tidio and records the terms URL
and review date. This safe gate supersedes the earlier suggestion that Scrapfly may proceed despite known site
terms; Scrapfly is only a technical fallback when no reviewed policy or robots rule prohibits access.

Pages that still block, and pages that need a login, stay unknown with the reason (no paste box, decided 2026-11-21). The agent never logs in.
