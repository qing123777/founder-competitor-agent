"""Drafted knowledge base rows: companies picked from the datasets, facts drafted from their official pages.

`scripts/build_knowledge_seed.py` reads each source page, checks every fact, and writes only the facts that
pass to `data/knowledge_base/seed.json`. A fact here is a draft, not yet a fact in the knowledge base.
Never put a price here: the checks reject it, and prices are read live on every run.
"""

from __future__ import annotations

from urllib.parse import urlparse

INDEX = "DeepNLP/AI-Agent-Marketplace-Index"
INDEX_FILE = "deepnlp_open_ai_agent_marketplace_index_2025_10.json"

DATASETS = [
    {
        "name": INDEX,
        "url": "https://huggingface.co/datasets/DeepNLP/AI-Agent-Marketplace-Index",
        "revision": "1841a45c97988351a01b736392f1446433080d15",
        "file": INDEX_FILE,
        "licence": "MIT",
        "licence_checked": "2026-11-22, dataset card metadata (license: mit)",
        "used_fields": "content_name, website, subfield (to pick candidates only)",
    },
    {
        "name": "DeepNLP/ai-agent-directory",
        "url": "https://huggingface.co/datasets/DeepNLP/ai-agent-directory",
        "revision": "7d4b772b76127b033c6a5b2ecb1408988d115b51",
        "file": "data_agent_ai-agent-directory_202503.json",
        "licence": "MIT",
        "licence_checked": "2026-11-22, dataset card metadata (license: mit)",
        "used_fields": "none yet: its 12 rows are directories and big platforms, not AI agent vendors",
    },
]


def _company(cid: str, name: str, row: str, facts: list[tuple], tags: list[tuple]) -> dict:
    return {
        "id": cid,
        "name": name,
        "dataset": {"name": INDEX, "file": INDEX_FILE, "unique_id": row},
        "facts": [{"field": f, "value": v, "source_url": s, "quote": q} for f, v, s, q in facts],
        "tags": [{"kind": k, "value": v, "source_url": s, "quote": q} for k, v, s, q in tags],
    }


def _site(pricing: str, about: str | None = None) -> list[tuple]:
    """URL facts: the pricing and About pages that were read, and the website they are on."""
    url = urlparse(pricing)
    rows = [("website", f"{url.scheme}://{url.netloc}/", pricing, ""), ("pricing_page", pricing, pricing, "")]
    if about:
        rows.append(("about_page", about, about, ""))
    return rows


TIDIO_P, TIDIO_A = "https://www.tidio.com/pricing/", "https://www.tidio.com/about-us/"
CHATFUEL_P, CHATFUEL_A = "https://chatfuel.com/pricing", "https://chatfuel.com/about"
LOVABLE_P = "https://lovable.dev/pricing"
JACE_P, JACE_A = "https://jace.ai/pricing", "https://jace.ai/about"
NEWO_P, NEWO_A = "https://newo.ai/pricing/", "https://newo.ai/about/"
PARLOA_P = "https://www.parloa.com/pricing/"
CALLIN_P, CALLIN_A = "https://callin.io/pricing/", "https://callin.io/about/"
TACTIQ_P = "https://tactiq.io/pricing"
ZENDESK_P, ZENDESK_A = "https://www.zendesk.com/pricing/", "https://www.zendesk.com/company/"
FRESHDESK_P = "https://www.freshworks.com/freshdesk/pricing/"
FRESHWORKS_A = "https://www.freshworks.com/company/about/"
INTERCOM_P, INTERCOM_A = "https://www.intercom.com/pricing", "https://www.intercom.com/about"
KUSTOMER_P, KUSTOMER_A = "https://www.kustomer.com/pricing/", "https://www.kustomer.com/about-us/"
FORETHOUGHT_P, FORETHOUGHT_A = "https://forethought.ai/pricing/", "https://forethought.ai/about/"
TALKDESK_P = "https://www.talkdesk.com/pricing/"
GENESYS_P, GENESYS_A = "https://www.genesys.com/pricing", "https://www.genesys.com/company"
EGAIN_P, EGAIN_A = "https://www.egain.com/pricing/", "https://www.egain.com/company/"
DRUID_P, DRUID_A = "https://www.druidai.com/pricing", "https://www.druidai.com/about-us"
CRESTA_A = "https://cresta.com/about/"
COGNIGY_A = "https://www.cognigy.com/company"
VOICEFLOW_P, VOICEFLOW_A = "https://www.voiceflow.com/pricing", "https://www.voiceflow.com/about"
BOTPRESS_P, BOTPRESS_A = "https://botpress.com/pricing", "https://botpress.com/company"
RASA_P, RASA_A = "https://rasa.com/pricing/", "https://rasa.com/about/"
SINTRA_P = "https://sintra.ai/pricing"
YOURGPT_P = "https://yourgpt.ai/pricing"
CREWAI_P = "https://www.crewai.com/pricing"

DRAFTS = [
    _company(
        "tidio",
        "Tidio",
        "tidio-com/tidio-com",
        [
            (
                "what_it_does",
                "Customer service software with an optional AI agent",
                TIDIO_P,
                "Customer service plans, with or without AI",
            ),
            *_site(TIDIO_P, TIDIO_A),
            ("pricing_unit", "AI and human conversations", TIDIO_P, "AI + human conversations"),
        ],
        [
            ("does", "customer support", TIDIO_P, "Hire AI to handle customer service"),
            ("customer", "small businesses", TIDIO_P, "For small businesses starting with AI support."),
            ("pricing_unit", "conversation", TIDIO_P, "AI + human conversations"),
        ],
    ),
    _company(
        "chatfuel",
        "Chatfuel",
        "chatfuel/chatfuel",
        [
            (
                "what_it_does",
                "Conversational marketing and messaging for businesses",
                CHATFUEL_A,
                "simplify the way businesses communicate with their customers via conversational "
                "marketing and "
                "messaging",
            ),
            *_site(CHATFUEL_P, CHATFUEL_A),
            ("pricing_unit", "monthly plan with AI credits", CHATFUEL_P, "AI credits / mo"),
        ],
        [
            ("does", "sales and support chat", CHATFUEL_P, "For teams ready to sell and support with AI."),
            ("customer", "agencies", CHATFUEL_P, "For agencies running client businesses."),
            ("pricing_unit", "credit", CHATFUEL_P, "AI credits / mo"),
        ],
    ),
    _company(
        "lovable",
        "Lovable",
        "lovable-dev/lovable-dev",
        [
            (
                "what_it_does",
                "AI software engineer that builds websites and web apps from chat",
                LOVABLE_P,
                "Lovable is an AI software engineer, which enables anyone to build for the web.",
            ),
            *_site(LOVABLE_P),
            (
                "pricing_unit",
                "credits",
                LOVABLE_P,
                "Credits are units Lovable uses to measure and pay for usage across your workspace.",
            ),
        ],
        [
            ("does", "app builder", LOVABLE_P, "Simply chat to instantly build websites and web apps"),
            ("customer", "non-technical builders", LOVABLE_P, "with no technical knowledge needed"),
            (
                "pricing_unit",
                "credit",
                LOVABLE_P,
                "Credits are units Lovable uses to measure and pay for usage",
            ),
        ],
    ),
    _company(
        "jace",
        "Jace AI",
        "jace-ai/jace-ai",
        [
            (
                "what_it_does",
                "AI email assistant that drafts replies",
                JACE_P,
                "Drafts ready when you open your inbox",
            ),
            *_site(JACE_P, JACE_A),
            ("pricing_unit", "monthly credits", JACE_P, "credits from one monthly allowance"),
        ],
        [
            ("does", "email assistant", JACE_P, "Drafts ready when you open your inbox"),
            ("customer", "professionals", JACE_P, "Perfect for busy professionals"),
            ("pricing_unit", "credit", JACE_P, "credits from one monthly allowance"),
        ],
    ),
    _company(
        "newo",
        "Newo",
        "newo-ai/newo-ai",
        [
            (
                "what_it_does",
                "Voice AI agent that answers business phone calls",
                NEWO_A,
                "A Voice AI for businesses that cannot afford to miss a call",
            ),
            *_site(NEWO_P, NEWO_A),
            (
                "pricing_unit",
                "conversations the agent handles",
                NEWO_P,
                "Pay for the conversations your agent actually handles",
            ),
        ],
        [
            ("does", "voice agent", NEWO_A, "A Voice AI for businesses that cannot afford to miss a call"),
            (
                "customer",
                "small businesses",
                NEWO_A,
                "We unleash the superpowers of small and medium businesses",
            ),
            ("pricing_unit", "conversation", NEWO_P, "Pay for the conversations your agent actually handles"),
        ],
    ),
    _company(
        "parloa",
        "Parloa",
        "parloa-com/parloa-com",
        [
            *_site(PARLOA_P),
            (
                "pricing_unit",
                "per minute for voice, per interaction for chat",
                PARLOA_P,
                "Parloa uses consumption-based pricing: per minute for voice and per interaction for chat.",
            ),
        ],
        [
            ("does", "voice agent", PARLOA_P, "per minute for voice and per interaction for chat"),
            ("pricing_unit", "minute", PARLOA_P, "per minute for voice"),
            ("pricing_unit", "interaction", PARLOA_P, "per interaction for chat"),
        ],
    ),
    _company(
        "callin",
        "Callin.io",
        "callin-io/callin-io",
        [
            (
                "what_it_does",
                "Conversational AI voice agents",
                CALLIN_A,
                "conversational AI voice technology",
            ),
            *_site(CALLIN_P, CALLIN_A),
            ("pricing_unit", "per minute", CALLIN_P, "flat rate per minute"),
        ],
        [
            ("does", "voice agent", CALLIN_A, "conversational AI voice technology"),
            ("customer", "agencies", CALLIN_P, "White-label Callin.io under your brand."),
            ("pricing_unit", "minute", CALLIN_P, "flat rate per minute"),
        ],
    ),
    _company(
        "tactiq",
        "Tactiq",
        "tactiq-io/tactiq-io",
        [
            (
                "what_it_does",
                "Meeting transcripts and AI summaries",
                TACTIQ_P,
                "Transcribe meetings in real-time",
            ),
            *_site(TACTIQ_P),
            ("pricing_unit", "per user per month", TACTIQ_P, "Per user/mo."),
        ],
        [
            ("does", "meeting notes", TACTIQ_P, "Generate summaries from meeting transcripts."),
            ("customer", "teams", TACTIQ_P, "Built for teams that take their meetings seriously."),
            ("pricing_unit", "seat", TACTIQ_P, "Per user/mo."),
        ],
    ),
    _company(
        "rasa",
        "Rasa",
        "rasa/rasa",
        [
            (
                "what_it_does",
                "Platform for building AI agents",
                RASA_A,
                "Rasa is the agent building platform for AI product teams.",
            ),
            *_site(RASA_P, RASA_A),
        ],
        [
            ("does", "agent platform", RASA_A, "Rasa is the agent building platform for AI product teams."),
            (
                "customer",
                "enterprise",
                RASA_A,
                "Enterprises across banking, telecom, healthcare, and retail use Rasa",
            ),
        ],
    ),
    _company(
        "sintra",
        "Sintra AI",
        "sintra-ai/sintra-ai",
        [
            (
                "what_it_does",
                "AI employees for business tasks such as social media, sales and support",
                SINTRA_P,
                "Your AI employees are ready to help turn your vision into reality.",
            ),
            *_site(SINTRA_P),
            ("pricing_unit", "monthly credits", SINTRA_P, "Credits a month are enough for your socials"),
        ],
        [
            ("does", "AI employees", SINTRA_P, "Your plan includes all 12 AI Employees"),
            ("customer", "business owners", SINTRA_P, "Business owners trust"),
            ("pricing_unit", "credit", SINTRA_P, "Credits a month are enough for your socials"),
        ],
    ),
    _company(
        "yourgpt",
        "YourGPT",
        "yourgpt-ai/yourgpt-ai",
        [
            (
                "what_it_does",
                "AI chatbots that escalate to a human agent",
                YOURGPT_P,
                "Escalate to Human agent",
            ),
            *_site(YOURGPT_P),
            ("pricing_unit", "monthly plan with AI credits", YOURGPT_P, "AI Credits are used for AI Task."),
        ],
        [
            ("does", "customer support", YOURGPT_P, "Escalate to Human agent"),
            ("pricing_unit", "credit", YOURGPT_P, "AI Credits are used for AI Task."),
        ],
    ),
    _company(
        "crewai",
        "CrewAI",
        "crewai-com/crewai-com",
        [
            (
                "what_it_does",
                "Platform to build and run agentic workflows",
                CREWAI_P,
                "Build an agentic workflow today",
            ),
            *_site(CREWAI_P),
            ("pricing_unit", "workflow executions", CREWAI_P, "workflow executions/month"),
        ],
        [
            ("does", "agent platform", CREWAI_P, "a unified build and runtime platform"),
            ("customer", "enterprise", CREWAI_P, "CrewAI unblocks the enterprise agent backlog"),
            ("pricing_unit", "workflow execution", CREWAI_P, "workflow executions/month"),
        ],
    ),
    _company(
        "zendesk",
        "Zendesk",
        "zendesk-com/zendesk-com",
        [
            (
                "what_it_does",
                "AI customer service and help desk software",
                ZENDESK_P,
                "Pricing for the #1 AI customer service solution",
            ),
            *_site(ZENDESK_P, ZENDESK_A),
            (
                "pricing_unit",
                "per agent per month, plus per automated resolution",
                ZENDESK_P,
                "Zendesk pricing is primarily seat-based (per agent, per month)",
            ),
        ],
        [
            ("does", "customer support", ZENDESK_P, "Pricing for the #1 AI customer service solution"),
            ("does", "helpdesk", ZENDESK_A, "Help desk ticketing software"),
            (
                "pricing_unit",
                "seat",
                ZENDESK_P,
                "Zendesk pricing is primarily seat-based (per agent, per month)",
            ),
            (
                "pricing_unit",
                "resolution",
                ZENDESK_P,
                "Paying per automated resolution means that you pay only for customer requests that were "
                "successfully resolved by the AI agent",
            ),
        ],
    ),
    _company(
        "freshdesk",
        "Freshdesk",
        "freshdesk/freshdesk",
        [
            (
                "what_it_does",
                "AI-powered customer service helpdesk",
                FRESHDESK_P,
                "Explore Freshdesk to deliver AI-powered customer service",
            ),
            *_site(FRESHDESK_P, FRESHWORKS_A),
            ("pricing_unit", "per agent per month", FRESHDESK_P, "/agent/month, billed annually"),
        ],
        [
            (
                "does",
                "customer support",
                FRESHDESK_P,
                "Explore Freshdesk to deliver AI-powered customer service",
            ),
            ("does", "helpdesk", FRESHDESK_P, "Multilingual helpdesk"),
            ("customer", "businesses", FRESHDESK_P, "Trusted by 74,000+ Businesses Worldwide"),
            ("pricing_unit", "seat", FRESHDESK_P, "/agent/month, billed annually"),
        ],
    ),
    _company(
        "intercom",
        "Intercom",
        "intercom-com/intercom-com",
        [
            (
                "what_it_does",
                "Helpdesk with the Fin AI agent built in",
                INTERCOM_P,
                "Intercom helpdesk plans with Fin AI Agent built in",
            ),
            *_site(INTERCOM_P, INTERCOM_A),
            (
                "pricing_unit",
                "per seat, plus per AI-resolved conversation",
                INTERCOM_P,
                "You’re only charged at most once per conversation",
            ),
        ],
        [
            ("does", "customer support", INTERCOM_A, "Fin is defining the AI era of customer experience"),
            ("does", "helpdesk", INTERCOM_P, "Intercom helpdesk plans with Fin AI Agent built in"),
            (
                "customer",
                "startups and enterprise",
                INTERCOM_P,
                "Intercom for scale: Startups, Small business, Enterprise",
            ),
            ("pricing_unit", "seat", INTERCOM_P, "per seat/mo"),
            ("pricing_unit", "conversation", INTERCOM_P, "You’re only charged at most once per conversation"),
        ],
    ),
    _company(
        "kustomer",
        "Kustomer",
        "kustomer-com/kustomer-com",
        [
            (
                "what_it_does",
                "Customer service platform with AI agents",
                KUSTOMER_A,
                "The dedicated platform for some of the most innovative customer service brands",
            ),
            *_site(KUSTOMER_P, KUSTOMER_A),
        ],
        [
            ("does", "customer support", KUSTOMER_P, "Orchestrate smarter AI-powered service at any scale"),
        ],
    ),
    _company(
        "forethought",
        "Forethought",
        "forethought-ai/forethought-ai",
        [
            (
                "what_it_does",
                "AI agents for customer service, now part of Zendesk",
                FORETHOUGHT_A,
                "Self-improving AI agents for customer service, now part of Zendesk",
            ),
            *_site(FORETHOUGHT_P, FORETHOUGHT_A),
            (
                "pricing_unit",
                "platform fee plus outcome-based price",
                FORETHOUGHT_P,
                "Our pricing model is a blend of platform access fees and an outcome-based pricing cost",
            ),
        ],
        [
            ("does", "customer support", FORETHOUGHT_A, "Self-improving AI agents for customer service"),
            (
                "customer",
                "support teams",
                FORETHOUGHT_P,
                "Built for support leaders who want smarter, scalable service",
            ),
            ("pricing_unit", "outcome", FORETHOUGHT_P, "an outcome-based pricing cost"),
        ],
    ),
    _company(
        "talkdesk",
        "Talkdesk",
        "talkdesk-com/talkdesk-com",
        [
            (
                "what_it_does",
                "AI-powered contact center software",
                TALKDESK_P,
                "Get pricing on our AI-powered contact center solutions.",
            ),
            *_site(TALKDESK_P),
            ("pricing_unit", "per user per month", TALKDESK_P, "Per user, Per month"),
        ],
        [
            ("does", "contact center", TALKDESK_P, "Get pricing on our AI-powered contact center solutions."),
            (
                "does",
                "voice agent",
                TALKDESK_P,
                "Agentic AI virtual assistant for voice and digital channels",
            ),
            ("customer", "small businesses", TALKDESK_P, "Talkdesk Express, built for small businesses."),
            ("pricing_unit", "seat", TALKDESK_P, "Per user, Per month"),
        ],
    ),
    _company(
        "genesys",
        "Genesys",
        "genesys-com/genesys-com",
        [
            (
                "what_it_does",
                "Customer experience and cloud contact center software",
                GENESYS_A,
                "Genesys is a global leader in customer experience and cloud contact center solutions",
            ),
            *_site(GENESYS_P, GENESYS_A),
            (
                "pricing_unit",
                "per user per month, or by active hours",
                GENESYS_P,
                "per user/month billed annually",
            ),
        ],
        [
            (
                "does",
                "contact center",
                GENESYS_A,
                "Genesys is a global leader in customer experience and cloud contact center solutions",
            ),
            ("pricing_unit", "seat", GENESYS_P, "per user/month billed annually"),
            ("pricing_unit", "hour", GENESYS_P, "bills users only for the time they are actively engaged"),
        ],
    ),
    _company(
        "egain",
        "eGain",
        "egain-com/egain-com",
        [
            (
                "what_it_does",
                "AI knowledge management and AI agent for customer service",
                EGAIN_A,
                "AI-powered knowledge management for exceptional customer experience.",
            ),
            *_site(EGAIN_P, EGAIN_A),
            (
                "pricing_unit",
                "per resolution or per user",
                EGAIN_P,
                "Pay per resolution to align cost directly to AI performance, or per user for predictable "
                "monthly spend.",
            ),
        ],
        [
            (
                "does",
                "customer support",
                EGAIN_P,
                "Automate customer resolutions with AI grounded in trusted knowledge.",
            ),
            (
                "does",
                "knowledge base",
                EGAIN_A,
                "AI-powered knowledge management for exceptional customer experience.",
            ),
            ("customer", "enterprise", EGAIN_A, "Global 2000 companies and government organizations"),
            ("pricing_unit", "resolution", EGAIN_P, "Pay per resolution"),
            ("pricing_unit", "seat", EGAIN_P, "per user for predictable monthly spend"),
        ],
    ),
    _company(
        "druid",
        "Druid AI",
        "druidai-com/druidai-com",
        [
            (
                "what_it_does",
                "AI agents that work inside business systems",
                DRUID_A,
                "Trusted AI agents built to work inside complex business systems.",
            ),
            *_site(DRUID_P, DRUID_A),
        ],
        [
            ("does", "agent platform", DRUID_P, "AI agent builder"),
            ("does", "customer support", DRUID_A, "queries resolved automatically through AI agents"),
            ("customer", "enterprise", DRUID_P, "enterprises using Druid AI"),
        ],
    ),
    _company(
        "cresta",
        "Cresta",
        "cresta/cresta",
        [
            (
                "what_it_does",
                "AI platform for customer experience and contact centers",
                CRESTA_A,
                "Transform customer experiences with the AI operating system for customer experience.",
            ),
            ("website", "https://cresta.com/", CRESTA_A, ""),
            ("about_page", CRESTA_A, CRESTA_A, ""),
        ],
        [
            (
                "does",
                "contact center",
                CRESTA_A,
                "Transform customer experiences with the AI operating system for customer experience.",
            ),
            ("customer", "enterprise", CRESTA_A, "enterprise-grade developer tools and infrastructure"),
        ],
    ),
    _company(
        "cognigy",
        "NiCE Cognigy",
        "cognigy-com/cognigy-com",
        [
            (
                "what_it_does",
                "Conversational AI platform for customer service automation",
                COGNIGY_A,
                "the ultimate customer service automation platform, using Conversational AI",
            ),
            ("website", "https://www.cognigy.com/", COGNIGY_A, ""),
            ("about_page", COGNIGY_A, COGNIGY_A, ""),
        ],
        [
            ("does", "customer support", COGNIGY_A, "Global Leader in AI-driven Customer Service Solutions"),
            ("does", "agent platform", COGNIGY_A, "the ultimate customer service automation platform"),
            (
                "customer",
                "enterprise",
                COGNIGY_A,
                "how enterprises are creating customer service loved by everyone",
            ),
        ],
    ),
    _company(
        "voiceflow",
        "Voiceflow",
        "voiceflow-com/voiceflow-com",
        [
            (
                "what_it_does",
                "Platform for customer service teams to build AI agents",
                VOICEFLOW_P,
                "The complete platform for enterprise CX teams",
            ),
            *_site(VOICEFLOW_P, VOICEFLOW_A),
            (
                "pricing_unit",
                "usage-based billing",
                VOICEFLOW_P,
                "Usage-based billing with optional auto top-ups",
            ),
        ],
        [
            ("does", "agent platform", VOICEFLOW_A, "Empower ambitious teams to build the world"),
            (
                "does",
                "customer support",
                VOICEFLOW_A,
                "We believe great customer service builds great companies",
            ),
            ("customer", "agencies", VOICEFLOW_P, "Build AI agents for your clients."),
            ("pricing_unit", "usage", VOICEFLOW_P, "Usage-based billing"),
        ],
    ),
    _company(
        "botpress",
        "Botpress",
        "botpress-botpress/botpress-botpress",
        [
            (
                "what_it_does",
                "Platform to build AI agents, with an AI helpdesk",
                BOTPRESS_A,
                "The best way to build and deploy AI agents.",
            ),
            *_site(BOTPRESS_P, BOTPRESS_A),
            (
                "pricing_unit",
                "plans with seats and included AI usage",
                BOTPRESS_P,
                "Unlimited AI agents and AI spend included.",
            ),
        ],
        [
            ("does", "agent platform", BOTPRESS_A, "The best way to build and deploy AI agents."),
            ("does", "helpdesk", BOTPRESS_P, "Botpress Desk: the AI helpdesk built for complex support"),
            (
                "pricing_unit",
                "seat",
                BOTPRESS_P,
                "Seats are the number of people who can access and work in your workspace.",
            ),
        ],
    ),
]
