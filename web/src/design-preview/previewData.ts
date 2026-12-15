// Stub data for the design preview (#/design-preview). Nothing here talks to the API. Company names and
// tags stand for web-search finds; "Replydesk" and "Helpwave" are made up. Prices and quotes are invented for the mock and are not real claims.
import type { Claim, ClaimKind, FollowUp, Label, Review, RunUsage } from "@/api";
import type { ReviewApi } from "@/RunReview";

export const PRODUCT_DESCRIPTION =
  "An AI support agent for SaaS companies with 20-200 staff, priced per conversation.";

/* ------------------------------------------------------------------ screen 2: competitors */

export type TagKind = "does" | "customer" | "pricing_unit";
export interface Tag {
  kind: TagKind;
  value: string;
}
export interface Proposal {
  id: string;
  name: string;
  website: string;
  whatItDoes: string;
  tags: Tag[];
}

export const TAG_KINDS: TagKind[] = ["does", "customer", "pricing_unit"];
export const TAG_KIND_NAMES: Record<TagKind, string> = {
  does: "What it does",
  customer: "Customer type",
  pricing_unit: "Pricing unit",
};

export const PRODUCT_TAGS: Tag[] = [
  { kind: "does", value: "customer support" },
  { kind: "customer", value: "small businesses" },
  { kind: "pricing_unit", value: "conversation" },
];

const t = (does: string | null, customer: string | null, unit: string | null): Tag[] =>
  [
    does ? { kind: "does" as const, value: does } : null,
    customer ? { kind: "customer" as const, value: customer } : null,
    unit ? { kind: "pricing_unit" as const, value: unit } : null,
  ].filter((x): x is Tag => x !== null);

export const PROPOSALS: Proposal[] = [
  {
    id: "tidio",
    name: "Tidio",
    website: "tidio.com",
    whatItDoes: "AI customer service chatbot software",
    tags: t("customer support", "small businesses", "conversation"),
  },
  {
    id: "replydesk",
    name: "Replydesk",
    website: "replydesk.io",
    whatItDoes: "AI agent that answers SaaS support tickets",
    tags: t("customer support", "small businesses", "resolution"),
  },
  {
    id: "newo",
    name: "Newo",
    website: "newo.ai",
    whatItDoes: "AI receptionist that answers calls and chats",
    tags: t("voice agent", "small businesses", "conversation"),
  },
];

export const SPARES: Proposal[] = [
  {
    id: "yourgpt",
    name: "YourGPT",
    website: "yourgpt.ai",
    whatItDoes: "AI chatbot and helpdesk for support teams",
    tags: t("customer support", null, "credit"),
  },
  {
    id: "chatfuel",
    name: "Chatfuel",
    website: "chatfuel.com",
    whatItDoes: "AI chat agents for sales and support on messaging apps",
    tags: t("sales and support chat", "agencies", "credit"),
  },
  {
    id: "helpwave",
    name: "Helpwave",
    website: "helpwave.app",
    whatItDoes: "AI inbox assistant for customer success teams",
    tags: t("customer support", null, "seat"),
  },
  {
    id: "sintra",
    name: "Sintra AI",
    website: "sintra.ai",
    whatItDoes: "AI employees for small business tasks",
    tags: t("AI employees", "business owners", "credit"),
  },
  {
    id: "parloa",
    name: "Parloa",
    website: "parloa.com",
    whatItDoes: "AI voice agents for contact centres",
    tags: t("voice agent", null, "interaction"),
  },
];

const toApi = (p: Proposal): import("@/api").ProposedCompetitor => ({
  name: p.name,
  origin: "web search",
  website: p.website,
  pricing_url: `${p.website.replace(/\/$/, "")}/pricing`,
  what_it_does: p.whatItDoes,
  tags: p.tags,
  overlap: p.tags.filter((t) => PRODUCT_TAGS.some((m) => m.kind === t.kind && m.value === t.value)),
});

/** The stub proposals in the API's shape, for the real CompetitorProposal component; the spares are the
 * stored candidates "More candidates" shows first. */
export function stubApiProposal(): import("@/api").Proposal {
  return {
    product_tags: PRODUCT_TAGS,
    note: null,
    competitors: PROPOSALS.map(toApi),
    alternatives: SPARES.map(toApi),
  };
}

export const isShared = (tag: Tag) => PRODUCT_TAGS.some((m) => m.kind === tag.kind && m.value === tag.value);
export const sharedCount = (p: Proposal) => p.tags.filter(isShared).length;

/* ------------------------------------------------------------------ screen 4: evidence matrix */

const READ_AT = "2026-11-23T09:12:00+00:00";

function claim(
  id: string,
  company: string,
  plan: string,
  kind: ClaimKind,
  value_text: string,
  label: Label | null,
  quote: string,
  url: string,
  extra: Partial<Claim> = {},
): Claim {
  const n = Number(id.slice(1));
  return {
    id,
    company,
    plan,
    kind,
    value_text,
    quote,
    label,
    reason: null,
    citation: n,
    support_check: label === "verified" ? { quote_found: true, numbers_match: true, nli_score: 0.96 } : null,
    source: {
      id: n,
      url,
      source_type: "official",
      access_state: "readable",
      read_at: READ_AT,
      page_date: null,
      has_saved_page: true,
    },
    ...extra,
  };
}

export const MATRIX_CLAIMS: Claim[] = [
  claim(
    "c1",
    "Tidio",
    "Starter",
    "price",
    "$29 / month",
    "verified",
    "Starter $29 /month",
    "https://tidio.com/pricing",
  ),
  claim(
    "c2",
    "Tidio",
    "Growth",
    "included",
    "250 conversations a month",
    "verified",
    "Up to 250 AI conversations per month",
    "https://tidio.com/pricing",
  ),
  claim(
    "c3",
    "Replydesk",
    "Pay as you go",
    "price",
    "$0.99 / resolution",
    "conflicting",
    "$0.99 per resolved conversation",
    "https://replydesk.io/pricing",
    {
      reason: "The pricing page says $0.99; the help centre says $1.20 per resolution.",
      support_check: { quote_found: true, numbers_match: false, nli_score: 0.61 },
    },
  ),
  claim(
    "c4",
    "Replydesk",
    "Pay as you go",
    "price",
    "$0.79 / resolution",
    "outdated",
    "$0.79 per resolved conversation",
    "https://web.archive.org/web/2026/replydesk.io/pricing",
    {
      reason: "An archived copy from March 2026; the current page shows a different price.",
      replaced_by: "c3",
      source: {
        id: 4,
        url: "https://web.archive.org/web/2026/replydesk.io/pricing",
        source_type: "archived copy",
        access_state: "readable",
        read_at: READ_AT,
        page_date: "2026-03-14",
        has_saved_page: true,
      },
    },
  ),
  claim(
    "c5",
    "Newo",
    "Business",
    "price",
    "No public price",
    "unknown",
    "Contact sales for Business pricing",
    "https://newo.ai/pricing",
    {
      reason: "The page says “Contact sales”.",
      source: {
        id: 5,
        url: "https://newo.ai/pricing",
        source_type: "official",
        access_state: "contact sales",
        read_at: READ_AT,
        page_date: null,
        has_saved_page: true,
      },
    },
  ),
  claim(
    "c6",
    "YourGPT",
    "Basic",
    "price",
    "$49 / month",
    "verified",
    "Basic — $49 billed monthly",
    "https://yourgpt.ai/pricing",
  ),
  claim(
    "c7",
    "YourGPT",
    "All plans",
    "basic",
    "“#1 AI support agent”",
    "company-claimed",
    "The #1 AI support agent for growing teams",
    "https://yourgpt.ai",
  ),
  claim(
    "c9",
    "Replydesk",
    "Pay as you go",
    "price",
    "$1.20 / resolution",
    "conflicting",
    "$1.20 per resolved conversation",
    "https://replydesk.io/help/billing",
    {
      reason: "The help centre says $1.20; the pricing page says $0.99 per resolution.",
      support_check: { quote_found: true, numbers_match: false, nli_score: 0.58 },
    },
  ),
  claim(
    "c8",
    "Newo",
    "All plans",
    "basic",
    "Answers calls in 30+ languages",
    "company-claimed",
    "Answers calls in 30+ languages",
    "https://newo.ai",
  ),
  claim(
    "c10",
    "Tidio",
    "Free",
    "included",
    "100 conversations / month",
    "verified",
    "Free: 100 AI conversations per month",
    "https://tidio.com/pricing",
    { inclusion: "free quota" },
  ),
  claim(
    "c11",
    "YourGPT",
    "Basic",
    "included",
    "2,000 messages / month",
    "verified",
    "One AI agent, 2,000 messages.",
    "https://yourgpt.ai/pricing",
    { inclusion: "usage" },
  ),
  claim(
    "c12",
    "Replydesk",
    "All plans",
    "included",
    "Shopify integration",
    "company-claimed",
    "Works with Shopify out of the box",
    "https://replydesk.io",
    { inclusion: "feature" },
  ),
  claim(
    "c13",
    "Tidio",
    "All plans",
    "basic",
    "Used by 300,000+ businesses",
    "company-claimed",
    "Trusted by 300,000+ businesses",
    "https://tidio.com",
  ),
];

const PAGES: Record<number, string> = {
  1: "Pricing\n\nFree\n$0 /month\n\nStarter $29 /month\nBilled monthly. Live chat, 100 AI conversations.\n\nGrowth\nUp to 250 AI conversations per month\n\nPlus\nTalk to sales",
  2: "Pricing\n\nGrowth\nUp to 250 AI conversations per month\nAll Starter features, plus analytics.",
  3: "Pricing\n\nPay as you go\n$0.99 per resolved conversation\nNo seat fees. Cancel any time.",
  4: "Pricing (archived 14 March 2026)\n\nPay as you go\n$0.79 per resolved conversation",
  5: "Pricing\n\nStarter\nFor solo owners\n\nBusiness\nContact sales for Business pricing",
  6: "Plans\n\nBasic — $49 billed monthly\nOne AI agent, 2,000 messages.\n\nPro — $99 billed monthly",
  7: "YourGPT\n\nThe #1 AI support agent for growing teams\nStart free, no card needed.",
  8: "Newo\n\nAI receptionist\nAnswers calls in 30+ languages",
  10: "Pricing\n\nFree\nFree: 100 AI conversations per month\nLive chat for one seat.",
  11: "Plans\n\nBasic — $49 billed monthly\nOne AI agent, 2,000 messages.",
  12: "Replydesk\n\nWorks with Shopify out of the box\nAnswers order questions for you.",
  13: "Tidio\n\nTrusted by 300,000+ businesses\nCustomer service, made simple.",
  9: "Billing help\n\nHow much does a resolution cost?\nEach resolved conversation costs $1.20 per resolved conversation on Pay as you go.",
};

export const loadStubPage = async (sourceId: number) => PAGES[sourceId] ?? "";

/* ------------------------------------------------------------------ screen 3: usage (#43) */

/** The run's usage after `steps` progress events: it grows with the scripted run. */
export function usageAt(steps: number): RunUsage {
  const n = (per: number) => Math.round(steps * per);
  return {
    models: [
      {
        name: "openai/gpt-oss-120b:free",
        calls: n(0.6),
        input_tokens: n(0.6) * 3_400,
        output_tokens: n(0.6) * 180,
      },
      ...(steps > 20
        ? [{ name: "llama-3.3-70b-versatile", calls: 2, input_tokens: 6_100, output_tokens: 240 }]
        : []),
    ],
    tools: [
      { name: "record_claim", calls: n(0.2) },
      { name: "check_support", calls: n(0.18) },
      { name: "delegate_task", calls: n(0.2) },
      { name: "read_page", calls: n(0.05) },
      { name: "open_page", calls: Math.min(3, n(0.1)) },
    ].filter((t) => t.calls > 0),
    services: {
      searches: n(0.04),
      pages: Math.min(3, n(0.1)) + n(0.05),
      scrapfly: steps > 10 ? 1 : 0,
      wayback: 0,
      nli: n(0.18),
      rates: 0,
    },
  };
}

/* ------------------------------------------------------------------ screen 5: review cards + follow-ups */

const FOLLOWUPS: FollowUp[] = [
  {
    id: "f1",
    question: "Which competitors charge per resolution?",
    kind: "answer",
    answer:
      "**Replydesk** charges per resolved conversation, but two of its pages disagree:\n\n| Page | Price per resolution |\n|---|---|\n| Pricing page | $0.99 [3] |\n| Help centre | $1.20 [9] |\n\nAn archived copy showed $0.79 [4].",
    citations: [3, 9, 4],
    new_run_id: null,
  },
  {
    id: "f2",
    question: "So what should I charge?",
    kind: "no_price",
    answer:
      "I don't suggest a price for your product. The matrix shows how the closest competitors charge; the decision is yours.",
    citations: [],
    new_run_id: null,
  },
];

/** A review API that keeps everything in memory, for the preview. */
export function stubReviewApi(): ReviewApi {
  let review: Review = {
    checkpoint: null,
    followups: FOLLOWUPS,
    currency: null,
    currencies: ["EUR", "GBP", "MYR", "SGD", "USD"],
    // The same companies as the matrix: Replydesk's conflicting price is the card, and the unit prices are
    // worked out from the matrix's claims.
    cards: [
      {
        id: "card-replydesk",
        company: "Replydesk",
        plan: "Pay as you go",
        kind: "price",
        inclusion: null,
        unit: "resolution",
        sides: [
          {
            source_id: 3,
            claim_ids: ["c3"],
            value_text: "$0.99 / resolution",
            quote: "$0.99 per resolved conversation",
            url: "https://replydesk.io/pricing",
            page_date: null,
            citation: 3,
          },
          {
            source_id: 9,
            claim_ids: ["c9"],
            value_text: "$1.20 / resolution",
            quote: "$1.20 per resolved conversation",
            url: "https://replydesk.io/help/billing",
            page_date: null,
            citation: 9,
          },
        ],
        answer: null,
        dismissed: false,
      },
    ],
    unit_prices: [
      {
        unit: "conversation",
        prices: [
          {
            company: "Tidio",
            plan: "Starter",
            currency: "$",
            low: "0.29",
            high: "0.29",
            working: "monthly price $29 ÷ 100 conversation included = $0.29 per conversation",
            claim_ids: ["c1"],
            citations: [1],
            unknown: null,
          },
        ],
      },
      {
        unit: "resolution",
        prices: [
          {
            company: "Replydesk",
            plan: "Pay as you go",
            currency: "$",
            low: "0.99",
            high: "1.20",
            working: "two prices from two pages: $0.99 and $1.20 per resolution",
            claim_ids: ["c3", "c9"],
            citations: [3, 9],
            unknown: null,
          },
          {
            company: "Newo",
            plan: "Business",
            currency: null,
            low: null,
            high: null,
            working: null,
            claim_ids: ["c5"],
            citations: [5],
            unknown: "contact sales: no price on the page",
          },
        ],
      },
      {
        unit: "message",
        prices: [
          {
            company: "YourGPT",
            plan: "Basic",
            currency: "$",
            low: "0.0245",
            high: "0.0245",
            working: "monthly price $49 ÷ 2000 message included = $0.0245 per message",
            claim_ids: ["c6"],
            citations: [6],
            unknown: null,
          },
        ],
      },
    ],
    ranges: [
      { unit: "conversation", currency: "$", low: "0.29", high: "0.29", known: 1, total: 1, unknown: [] },
      {
        unit: "resolution",
        currency: "$",
        low: "0.99",
        high: "1.20",
        known: 1,
        total: 2,
        unknown: [{ company: "Newo", plan: "Business", reason: "contact sales: no price on the page" }],
      },
      { unit: "message", currency: "$", low: "0.0245", high: "0.0245", known: 1, total: 1, unknown: [] },
    ],
  };
  return {
    getReview: async () => review,
    answerCard: async (_id, cardId, sourceId) => {
      review = {
        ...review,
        cards: review.cards.map((c) => (c.id === cardId ? { ...c, answer: sourceId, dismissed: false } : c)),
      };
      return review.cards.find((c) => c.id === cardId) as (typeof review.cards)[number];
    },
    // "Not a real conflict", with a short wait like a real request.
    dismissCard: async (_id, cardId) => {
      await new Promise((done) => setTimeout(done, 500));
      review = {
        ...review,
        cards: review.cards.map((c) => (c.id === cardId ? { ...c, answer: null, dismissed: true } : c)),
      };
      return review.cards.find((c) => c.id === cardId) as (typeof review.cards)[number];
    },
    // Waits like the real server, which writes and checks the whole answer before sending it (#42).
    askFollowUp: async (_id, message) => {
      await new Promise((done) => setTimeout(done, 1800));
      return {
        id: `f${Date.now()}`,
        question: message,
        kind: "answer",
        answer:
          "Stub answer (the live app answers from the evidence): **Tidio** and **Replydesk** both state their prices on their own pages.\n\n| Company | Source |\n|---|---|\n| Tidio | [1] |\n| Replydesk | [3] |",
        citations: [1, 3],
        new_run_id: null,
      };
    },
  };
}
