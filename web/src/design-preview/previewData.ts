// Stub data for the design preview (#/design-preview). Nothing here talks to the API. Company names and
// tags come from data/knowledge_base/seed.json; "Replydesk" and "Helpwave" are made up to stand for
// web-search finds. Prices and quotes are invented for the mock and are not real claims.
import type { Claim, ClaimKind, FollowUp, Label, Review } from "@/api";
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
  /** kb: from the company directory. web: found by web search only. */
  origin: "kb" | "web";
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
    origin: "kb",
    whatItDoes: "AI customer service chatbot software",
    tags: t("customer support", "small businesses", "conversation"),
  },
  {
    id: "replydesk",
    name: "Replydesk",
    website: "replydesk.io",
    origin: "web",
    whatItDoes: "AI agent that answers SaaS support tickets",
    tags: t("customer support", "small businesses", "resolution"),
  },
  {
    id: "newo",
    name: "Newo",
    website: "newo.ai",
    origin: "kb",
    whatItDoes: "AI receptionist that answers calls and chats",
    tags: t("voice agent", "small businesses", "conversation"),
  },
];

export const SPARES: Proposal[] = [
  {
    id: "yourgpt",
    name: "YourGPT",
    website: "yourgpt.ai",
    origin: "kb",
    whatItDoes: "AI chatbot and helpdesk for support teams",
    tags: t("customer support", null, "credit"),
  },
  {
    id: "chatfuel",
    name: "Chatfuel",
    website: "chatfuel.com",
    origin: "kb",
    whatItDoes: "AI chat agents for sales and support on messaging apps",
    tags: t("sales and support chat", "agencies", "credit"),
  },
  {
    id: "helpwave",
    name: "Helpwave",
    website: "helpwave.app",
    origin: "web",
    whatItDoes: "AI inbox assistant for customer success teams",
    tags: t("customer support", null, "seat"),
  },
  {
    id: "sintra",
    name: "Sintra AI",
    website: "sintra.ai",
    origin: "kb",
    whatItDoes: "AI employees for small business tasks",
    tags: t("AI employees", "business owners", "credit"),
  },
  {
    id: "parloa",
    name: "Parloa",
    website: "parloa.com",
    origin: "kb",
    whatItDoes: "AI voice agents for contact centres",
    tags: t("voice agent", null, "interaction"),
  },
];

/** The stub proposals in the API's shape, for the real CompetitorProposal component. */
export function stubApiProposal(): import("@/api").Proposal {
  return {
    product_tags: PRODUCT_TAGS,
    note: null,
    competitors: PROPOSALS.map((p) => ({
      kb_id: p.origin === "web" ? null : p.id,
      name: p.name,
      origin: p.origin === "web" ? "web search" : "knowledge base",
      website: p.website,
      pricing_url: `${p.website.replace(/\/$/, "")}/pricing`,
      what_it_does: p.whatItDoes,
      tags: p.tags,
      overlap: p.tags.filter((t) => PRODUCT_TAGS.some((m) => m.kind === t.kind && m.value === t.value)),
    })),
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
    "c8",
    "Newo",
    "All plans",
    "basic",
    "Answers calls in 30+ languages",
    "company-claimed",
    "Answers calls in 30+ languages",
    "https://newo.ai",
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
};

export const loadStubPage = async (sourceId: number) => PAGES[sourceId] ?? "";

/* ------------------------------------------------------------------ screen 5: follow-ups + checkpoint */

const FOLLOWUPS: FollowUp[] = [
  {
    id: "f1",
    question: "Which competitors charge per resolution?",
    kind: "answer",
    answer: "Replydesk charges per resolved conversation; the price is conflicting between two of its pages.",
    citations: [3, 4],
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
    cards: [
      {
        id: "c1",
        company: "Fernly",
        plan: "Pro",
        kind: "price",
        inclusion: null,
        unit: "seat",
        sides: [
          {
            source_id: 1,
            claim_ids: ["c1"],
            value_text: "$59 per seat / month",
            quote: "Pro: $59 per seat / month",
            url: "https://fernly.example/pricing",
            page_date: null,
            citation: 1,
          },
          {
            source_id: 2,
            claim_ids: ["c2"],
            value_text: "$49 per seat / month",
            quote: "The Pro plan is $49 per seat / month.",
            url: "https://fernly.example/faq",
            page_date: null,
            citation: 2,
          },
        ],
        answer: null,
      },
    ],
    unit_prices: [
      {
        unit: "conversation",
        prices: [
          {
            company: "Fernly",
            plan: "Pro",
            currency: "$",
            low: "0.049",
            high: "0.049",
            working: "monthly price $49 ÷ 1000 conversation included = $0.049 per conversation",
            claim_ids: ["c1", "c2"],
            citations: [1, 2],
            unknown: null,
          },
          {
            company: "Fernly",
            plan: "Enterprise",
            currency: null,
            low: null,
            high: null,
            working: null,
            claim_ids: ["c3"],
            citations: [3],
            unknown: "contact sales: no price on the page",
          },
        ],
      },
    ],
    ranges: [
      {
        unit: "conversation",
        currency: "$",
        low: "0.049",
        high: "0.049",
        known: 1,
        total: 1,
        unknown: [],
      },
    ],
  };
  return {
    getReview: async () => review,
    answerCard: async (_id, cardId, sourceId) => {
      review = {
        ...review,
        cards: review.cards.map((c) => (c.id === cardId ? { ...c, answer: sourceId } : c)),
      };
      return review.cards.find((c) => c.id === cardId) as (typeof review.cards)[number];
    },
    checkIn: async (_id, decision) => {
      const c = { decision, reviewed_at: new Date().toISOString() };
      review = { ...review, checkpoint: c };
      return c;
    },
    askFollowUp: async (_id, message) => ({
      id: `f${Date.now()}`,
      question: message,
      kind: "answer",
      answer: "Stub answer: in the live app this comes from the evidence matrix.",
      citations: [1],
      new_run_id: null,
    }),
  };
}
