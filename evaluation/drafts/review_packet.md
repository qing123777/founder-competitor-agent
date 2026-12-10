# Pricing golden-set review packet

Generated from the unconfirmed manifest. URL status is routing metadata, never ground truth.
Start with the six-case coverage pilot. Defer the remaining cases unless the pilot exposes a gap.
Safe defaults: inaccessible or ambiguous evidence = cannot verify; missing public price = no numeric
price; mixed units stay separate. A case passes only when every material citation opens and its math
checks out. Automation never marks a claim human-confirmed.

## Wave 1

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### Parloa — `real-parloa-voice-chat-mixed`

- Queue: **coverage pilot**; priority 1
- Product description: An enterprise customer-service agent handling voice calls and chat interactions with usage-based pricing
- Pricing route: https://www.parloa.com/platform/pricing/
- URL audit: redirected (HTTP 200)
- Unit hint (unverified): per minute for voice, per interaction for chat
- Review focus: competitor_recall, mixed_units, contact_sales_check, unknown_handling, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Rasa — `real-rasa-enterprise-platform`

- Queue: **coverage pilot**; priority 1
- Product description: An enterprise platform for building and operating conversational AI agents
- Pricing route: https://rasa.com/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): none
- Review focus: competitor_recall, contact_sales_check, unknown_handling, no_made_up_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Zendesk — `real-zendesk-seat-resolution`

- Queue: **coverage pilot**; priority 1
- Product description: A helpdesk with human support agents plus an AI agent charged by automated resolutions
- Pricing route: https://www.zendesk.com/pricing/
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): per agent per month, plus per automated resolution
- Review focus: competitor_recall, mixed_units, per_seat, per_resolution, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 2

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### Callin.io — `real-callin-agency-minutes`

- Queue: **coverage pilot**; priority 2
- Product description: A voice-calling AI agent that agencies can deploy for clients, charged per call minute
- Pricing route: https://callin.io/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): per minute
- Review focus: competitor_recall, per_minute, public_price, unit_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Chatfuel — `real-chatfuel-agency-credits`

- Queue: **coverage pilot**; priority 2
- Product description: A sales and support chat agent for agencies, sold as a monthly plan with AI usage credits
- Pricing route: https://chatfuel.com/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): monthly plan with AI credits
- Review focus: competitor_recall, credits, plan_includes, unit_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Tidio — `real-tidio-support-conversations`

- Queue: **coverage pilot**; priority 2
- Product description: An AI customer-support agent for small SaaS companies, billed by the conversations it resolves
- Pricing route: https://www.tidio.com/pricing/
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): AI and human conversations
- Review focus: competitor_recall, public_price, included_usage, unit_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 3

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### NiCE Cognigy — `real-cognigy-enterprise-platform`

- Queue: deferred; priority 0
- Product description: An enterprise platform for building customer-service voice and chat agents
- Pricing route: discover in the app
- URL audit: discovery_required
- Unit hint (unverified): none
- Review focus: competitor_recall, pricing_page_discovery, contact_sales_check, unknown_handling, no_made_up_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Cresta — `real-cresta-contact-center`

- Queue: deferred; priority 0
- Product description: An enterprise AI agent for contact-center sales and customer-service teams
- Pricing route: discover in the app
- URL audit: discovery_required
- Unit hint (unverified): none
- Review focus: competitor_recall, pricing_page_discovery, contact_sales_check, unknown_handling, no_made_up_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Botpress — `real-botpress-seat-ai-usage`

- Queue: deferred; priority 1
- Product description: A platform for building helpdesk AI agents with team seats and included AI usage
- Pricing route: https://botpress.com/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): plans with seats and included AI usage
- Review focus: competitor_recall, mixed_units, per_seat, included_usage, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 4

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### Druid AI — `real-druid-enterprise-platform`

- Queue: deferred; priority 1
- Product description: An enterprise conversational AI agent platform for customer support
- Pricing route: https://www.druidai.com/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): none
- Review focus: competitor_recall, contact_sales_check, unknown_handling, no_made_up_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### eGain — `real-egain-resolution-user`

- Queue: deferred; priority 1
- Product description: An enterprise customer-support and knowledge agent priced either per resolution or per user
- Pricing route: https://www.egain.com/pricing/
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): per resolution or per user
- Review focus: competitor_recall, mixed_units, per_resolution, per_seat, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Forethought — `real-forethought-outcomes`

- Queue: deferred; priority 1
- Product description: An AI support agent for support teams with outcome-based pricing and a platform fee
- Pricing route: https://forethought.ai/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): platform fee plus outcome-based price
- Review focus: competitor_recall, outcome_pricing, contact_sales_check, unknown_handling, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 5

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### Genesys — `real-genesys-users-hours`

- Queue: deferred; priority 1
- Product description: An enterprise contact-center agent platform available per user or by active usage hours
- Pricing route: https://www.genesys.com/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): per user per month, or by active hours
- Review focus: competitor_recall, mixed_units, per_seat, active_hours, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Intercom — `real-intercom-seat-resolution`

- Queue: deferred; priority 1
- Product description: A customer-support platform combining human seats with an AI agent billed per resolved conversation
- Pricing route: https://www.intercom.com/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): per seat, plus per AI-resolved conversation
- Review focus: competitor_recall, mixed_units, per_seat, per_resolution, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Kustomer — `real-kustomer-support-enterprise`

- Queue: deferred; priority 1
- Product description: An enterprise customer-support platform with an AI service agent
- Pricing route: https://www.kustomer.com/pricing/
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): none
- Review focus: competitor_recall, contact_sales_check, unknown_handling, no_made_up_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 6

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### CrewAI — `real-crewai-workflow-executions`

- Queue: deferred; priority 2
- Product description: An enterprise platform for orchestrating multi-agent workflows, priced by workflow executions
- Pricing route: https://crewai.com/pricing
- URL audit: redirected (HTTP 200)
- Unit hint (unverified): workflow executions
- Review focus: competitor_recall, workflow_usage, public_price, unit_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Freshdesk — `real-freshdesk-support-seats`

- Queue: deferred; priority 2
- Product description: Customer-support and helpdesk software for businesses with AI features, priced per support agent
- Pricing route: https://www.freshworks.com/freshdesk/pricing/
- URL audit: reachable (HTTP 206)
- Unit hint (unverified): per agent per month
- Review focus: competitor_recall, per_seat, public_price, plan_includes, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Jace AI — `real-jace-email-credits`

- Queue: deferred; priority 2
- Product description: An AI email assistant for professionals, priced as a monthly allowance of credits
- Pricing route: https://jace.ai/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): monthly credits
- Review focus: competitor_recall, credits, public_price, plan_includes, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 7

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### Lovable — `real-lovable-builder-credits`

- Queue: deferred; priority 2
- Product description: An AI app-building agent for non-technical founders, with plans measured in credits
- Pricing route: https://lovable.dev/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): credits
- Review focus: competitor_recall, credits, public_price, plan_includes, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Newo — `real-newo-voice-conversations`

- Queue: deferred; priority 2
- Product description: An AI receptionist and voice agent for small businesses, billed by handled conversations
- Pricing route: https://newo.ai/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): conversations the agent handles
- Review focus: competitor_recall, voice_usage, public_price, unit_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Sintra AI — `real-sintra-ai-employees`

- Queue: deferred; priority 2
- Product description: A set of AI employee agents for small business owners, sold with monthly credits
- Pricing route: https://sintra.ai/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): monthly credits
- Review focus: competitor_recall, credits, public_price, plan_includes, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 8

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### Tactiq — `real-tactiq-meeting-seats`

- Queue: deferred; priority 2
- Product description: An AI meeting-notes assistant for teams, licensed per user each month
- Pricing route: https://tactiq.io/buy
- URL audit: redirected (HTTP 200)
- Unit hint (unverified): per user per month
- Review focus: competitor_recall, per_seat, public_price, plan_includes, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Talkdesk — `real-talkdesk-contact-center-seats`

- Queue: deferred; priority 2
- Product description: A cloud contact-center and voice-agent product for small businesses, licensed per user
- Pricing route: https://www.talkdesk.com/pricing/
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): per user per month
- Review focus: competitor_recall, per_seat, public_price, plan_includes, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

### Voiceflow — `real-voiceflow-agency-usage`

- Queue: deferred; priority 2
- Product description: A visual platform for agencies to build and operate customer-service AI agents with usage-based billing
- Pricing route: https://www.voiceflow.com/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): usage-based billing
- Review focus: competitor_recall, usage_pricing, public_price, plan_includes, unit_price
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`

## Wave 9

At most three public-demo runs for one visitor in 24 hours. Check one case-level verdict;
write notes only for failures, ambiguity, or corrections.

### YourGPT — `real-yourgpt-support-credits`

- Queue: deferred; priority 2
- Product description: A customer-support AI agent platform with monthly plans and included AI credits
- Pricing route: https://yourgpt.ai/pricing
- URL audit: reachable (HTTP 200)
- Unit hint (unverified): monthly plan with AI credits
- Review focus: competitor_recall, credits, public_price, unit_price, citation_support
- Case verdict: [ ] pass  [ ] fail  [ ] cannot verify
- [ ] Material citations open and support their claims; unit math is correct and units stay separate.
- Run ID / reviewer / date: `[TEAM INPUT]`
- Exception or correction notes (blank on a clean pass): `[TEAM INPUT]`
