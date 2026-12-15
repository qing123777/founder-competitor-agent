// PROTOTYPE (branch prototype-competitor-prices, throwaway): real data from deployed run ecf52961
// (2026-12-15, "AI meeting notes assistant ... small sales teams"), labels as that run gave them.
import type { Claim, MarketRange, UnitPrice, UnitPriceGroup } from "@/api";

type L = "verified" | "unknown";
/** citation, company, plan, kind (p price / i included), value as on the page, billing, label */
export const FACTS: [number, string, string, "p" | "i", string, string, L][] = [
  [1, "Fathom", "Free", "p", "$0", "", "unknown"],
  [2, "Fathom", "Enterprise", "p", "$35 /month / per user", "annual", "verified"],
  [3, "Goelo", "Free", "p", "0€", "", "unknown"],
  [4, "Fathom", "Free", "i", "Unlimited recordings + transcriptions", "", "verified"],
  [5, "Goelo", "Starter", "p", "19€/ month per workspace", "monthly", "verified"],
  [6, "Fathom", "Free", "i", "Instant AI call summaries", "", "verified"],
  [7, "Goelo", "Scale", "p", "99€/ month per workspace", "monthly", "unknown"],
  [8, "Fathom", "Premium", "i", "Advanced call summaries", "", "verified"],
  [9, "Goelo", "Business", "p", "199€/ month per workspace", "monthly", "unknown"],
  [10, "Fathom", "Premium", "i", "AI-generated action items", "", "verified"],
  [11, "Goelo", "Custom", "p", "Contact sales", "", "unknown"],
  [12, "Fathom", "Team", "i", "Unlimited meetings captured & instant AI summaries", "", "verified"],
  [13, "Goelo", "Free", "i", "400 credits to start", "", "verified"],
  [14, "HappyScribe", "Free", "p", "Free", "", "unknown"],
  [15, "Fathom", "Team", "i", "(2 user min)", "", "verified"],
  [16, "Goelo", "Free", "i", "About 6 calls", "", "verified"],
  [17, "HappyScribe", "Basic", "p", "€17 / month Billed monthly", "monthly", "unknown"],
  [18, "Fathom", "Team", "i", "AI generated action items post-call", "", "unknown"],
  [19, "Goelo", "Starter", "i", "1,500 credits a month", "monthly", "verified"],
  [20, "HappyScribe", "Basic", "p", "€8.50 / month Billed annually · Save 50%", "annual", "verified"],
  [21, "Goelo", "Starter", "i", "About 23 calls", "", "verified"],
  [22, "HappyScribe", "Pro", "p", "€29 / month Billed monthly", "monthly", "verified"],
  [23, "Goelo", "Scale", "i", "9,000 credits a month", "monthly", "verified"],
  [24, "HappyScribe", "Pro", "p", "€19 / month Billed annually · Save 34%", "annual", "verified"],
  [25, "Goelo", "Scale", "i", "About 138 calls", "", "unknown"],
  [26, "HappyScribe", "Business", "p", "€89 / month Billed monthly", "monthly", "unknown"],
  [27, "HappyScribe", "Business", "p", "€59 / month Billed annually · Save 34%", "annual", "verified"],
  [28, "HappyScribe", "Pro", "p", "Additional seats at €19/month", "monthly", "verified"],
  [29, "HappyScribe", "Pro", "p", "Additional seats at €29/month", "monthly", "unknown"],
  [30, "HappyScribe", "Business", "p", "Additional seats at €19/month", "monthly", "unknown"],
];

/** Each competitor as the founder reads it: how it charges, then its plans from free to custom. Prices are
 * written short (the page's own figure); `cite` points at the fact above. */
export interface Plan {
  name: string;
  monthly?: { text: string; cite: number };
  annual?: { text: string; cite: number };
  extraSeat?: { text: string; cite: number };
  none?: string;
  gets?: { text: string; cite: number };
}
export interface Competitor {
  name: string;
  url: string;
  charges: string;
  plans: Plan[];
}

export const COMPETITORS: Competitor[] = [
  {
    name: "Fathom",
    url: "https://www.fathom.ai/pricing",
    charges: "Per user, per month",
    plans: [
      {
        name: "Free",
        monthly: { text: "$0", cite: 1 },
        gets: { text: "Unlimited recordings + transcriptions", cite: 4 },
      },
      { name: "Premium", none: "No price found", gets: { text: "Advanced call summaries", cite: 8 } },
      { name: "Team", none: "No price found", gets: { text: "2 users minimum", cite: 15 } },
      { name: "Enterprise", annual: { text: "$35 / user / mo", cite: 2 } },
    ],
  },
  {
    name: "Goelo",
    url: "https://www.goelo.com/pricing",
    charges: "Per workspace, members unlimited, credits per call",
    plans: [
      {
        name: "Free",
        monthly: { text: "0€", cite: 3 },
        gets: { text: "400 credits to start, about 6 calls", cite: 13 },
      },
      {
        name: "Starter",
        monthly: { text: "19€ / mo", cite: 5 },
        gets: { text: "1,500 credits a month, about 23 calls", cite: 19 },
      },
      {
        name: "Scale",
        monthly: { text: "99€ / mo", cite: 7 },
        gets: { text: "9,000 credits a month, about 138 calls", cite: 23 },
      },
      { name: "Business", monthly: { text: "199€ / mo", cite: 9 } },
      { name: "Custom", none: "Contact sales" },
    ],
  },
  {
    name: "HappyScribe",
    url: "https://www.happyscribe.com/pricing",
    charges: "Per seat, per month; cheaper billed yearly",
    plans: [
      { name: "Free", monthly: { text: "Free", cite: 14 } },
      { name: "Basic", monthly: { text: "€17 / mo", cite: 17 }, annual: { text: "€8.50 / mo", cite: 20 } },
      {
        name: "Pro",
        monthly: { text: "€29 / mo", cite: 22 },
        annual: { text: "€19 / mo", cite: 24 },
        extraSeat: { text: "€19 / mo", cite: 28 },
      },
      {
        name: "Business",
        monthly: { text: "€89 / mo", cite: 26 },
        annual: { text: "€59 / mo", cite: 27 },
        extraSeat: { text: "€19 / mo", cite: 30 },
      },
    ],
  },
];

export const labelOf = (cite: number): L => FACTS.find((f) => f[0] === cite)?.[6] ?? "unknown";

// ---- The current page's data, as the deployed review returned it ----
const up = (
  company: string,
  plan: string,
  cite: number,
  low: string | null,
  working: string | null,
  unknown: string | null,
): UnitPrice => ({
  company,
  plan,
  currency: low ? "EUR" : null,
  low,
  high: low,
  working,
  claim_ids: [`c${cite}`],
  citations: [cite],
  unknown,
});
const NV = "price not verified";
export const BEFORE_GROUPS: UnitPriceGroup[] = [
  { unit: "user", prices: [up("Fathom", "Free", 1, null, null, NV)] },
  { unit: "user per month", prices: [up("Fathom", "Enterprise", 2, null, null, "annual price only")] },
  { unit: "call", prices: [up("Goelo", "Free", 3, null, null, NV)] },
  {
    unit: "workspace",
    prices: [
      up("Goelo", "Starter", 5, "19", "€19 per workspace, as listed", null),
      up("Goelo", "Scale", 7, null, null, NV),
      up("Goelo", "Business", 9, null, null, NV),
    ],
  },
  {
    unit: "unit not stated",
    prices: [
      up("Goelo", "Custom", 11, null, null, "contact sales: no price on the page"),
      up("HappyScribe", "Free", 14, null, null, NV),
    ],
  },
  {
    unit: "month",
    prices: [
      up("HappyScribe", "Basic", 17, null, null, NV),
      up("HappyScribe", "Basic", 20, null, null, "annual price only"),
      up("HappyScribe", "Pro", 22, "29", "€29 per month, as listed", null),
      up("HappyScribe", "Business", 26, null, null, NV),
      up("HappyScribe", "Business", 27, null, null, "annual price only"),
    ],
  },
  {
    unit: "seat",
    prices: [
      up("HappyScribe", "Pro", 28, "19", "€19 per seat, as listed", null),
      up("HappyScribe", "Pro", 29, null, null, NV),
      up("HappyScribe", "Business", 30, null, null, NV),
    ],
  },
];
const rng = (
  unit: string,
  low: string | null,
  known: number,
  total: number,
  unknown: [string, string, string][],
): MarketRange => ({
  unit,
  currency: low ? "EUR" : null,
  low,
  high: low,
  known,
  total,
  unknown: unknown.map(([company, plan, reason]) => ({ company, plan, reason })),
});
export const BEFORE_RANGES: MarketRange[] = [
  rng("user", null, 0, 1, [["Fathom", "Free", NV]]),
  rng("user per month", null, 0, 1, [["Fathom", "Enterprise", "annual price only"]]),
  rng("call", null, 0, 1, [["Goelo", "Free", NV]]),
  rng("workspace", "19", 1, 1, [
    ["Goelo", "Scale", NV],
    ["Goelo", "Business", NV],
  ]),
  rng("month", "29", 1, 1, [
    ["HappyScribe", "Basic", NV],
    ["HappyScribe", "Basic", "annual price only"],
    ["HappyScribe", "Business", NV],
    ["HappyScribe", "Business", "annual price only"],
  ]),
  rng("seat", "19", 1, 1, [
    ["HappyScribe", "Pro", NV],
    ["HappyScribe", "Business", NV],
  ]),
];

/** The fact the citation panel opens in both variants: Goelo Scale, [7]. */
export const PANEL_CLAIM: Claim = {
  id: "c296",
  company: "Goelo",
  plan: "Scale",
  kind: "price",
  inclusion: null,
  value_text: "99€/ month per workspace",
  currency: "€",
  billing: "monthly",
  unit: "workspace",
  quote: "99€/ month\n\nper workspace",
  label: "unknown",
  reason: "Source does not support the claim",
  founder_pick: null,
  rounds_used: 1,
  amount: "99",
  replaced_by: null,
  citation: 7,
  support_check: { quote_found: true, numbers_match: true, nli_score: 0.1526 },
  source: {
    id: 47,
    url: "https://www.goelo.com/pricing",
    source_type: "official",
    access_state: "readable",
    read_at: "2026-12-15T07:44:20+00:00",
    page_date: null,
    has_saved_page: true,
  },
} as unknown as Claim;

export const SAVED_PAGE = `GOELO

No per-seat fees
# One subscription for your whole team.
Invite every rep, manager, and sales engineer at no extra cost.

### Free
Try Goelo on your own calls
0€
No card required
400 credits to start
About 6 calls

### Starter
For a founder or a solo rep
19€/ month

per workspace
1,500 credits a month
About 23 calls

### Scale
For a sales team of 2 to 5 reps
99€/ month

per workspace
9,000 credits a month
About 138 calls

### Business
For a full sales floor
199€/ month

per workspace
19,000 credits a month
About 292 calls

Included in every plan: Unlimited members, Recording & transcription, AI summaries, Shared workspace balance
Busier month? Custom plans are available. Talk to us`;
