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
                "AI customer service chatbot software",
                TIDIO_P,
                "AI customer service chatbot software",
            ),
            *_site(TIDIO_P, TIDIO_A),
            ("pricing_unit", "AI and human conversations", TIDIO_P, "AI + human conversations"),
        ],
        [
            ("does", "customer support", TIDIO_P, "AI customer service chatbot software"),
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
            ("customer", "teams", TACTIQ_P, "start free, scale with your team"),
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
                "Your AI Employees help you do more for your business",
            ),
            *_site(SINTRA_P),
            ("pricing_unit", "monthly credits", SINTRA_P, "Credits a month are enough for your socials"),
        ],
        [
            ("does", "AI employees", SINTRA_P, "Your AI Employees help you do more for your business"),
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
]
