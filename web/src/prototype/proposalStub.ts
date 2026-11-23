// PROTOTYPE (throwaway). Stub data for the #11 competitor proposal variants. Names and tags come from
// data/knowledge_base/seed.json; "Replydesk" and "Helpwave" are made up to stand for web-search finds.
import { useState } from "react";

export type TagKind = "does" | "customer" | "pricing_unit";

export interface Tag {
  kind: TagKind;
  value: string;
}

export interface Proposal {
  id: string;
  name: string;
  website: string;
  /** "kb": from the company directory. "web": found by web search, not in the directory. */
  origin: "kb" | "web";
  whatItDoes: string;
  tags: Tag[];
}

export const TAG_KIND_NAMES: Record<TagKind, string> = {
  does: "What it does",
  customer: "Customer type",
  pricing_unit: "Pricing unit",
};

export const PRODUCT_DESCRIPTION =
  "An AI support agent for SaaS companies with 20-200 staff, priced per conversation.";

/** Tags the main agent read from the founder's description. */
export const PRODUCT_TAGS: Tag[] = [
  { kind: "does", value: "customer support" },
  { kind: "customer", value: "small businesses" },
  { kind: "pricing_unit", value: "conversation" },
];

export const PROPOSALS: Proposal[] = [
  {
    id: "tidio",
    name: "Tidio",
    website: "tidio.com",
    origin: "kb",
    whatItDoes: "AI customer service chatbot software",
    tags: [
      { kind: "does", value: "customer support" },
      { kind: "customer", value: "small businesses" },
      { kind: "pricing_unit", value: "conversation" },
    ],
  },
  {
    id: "yourgpt",
    name: "YourGPT",
    website: "yourgpt.ai",
    origin: "kb",
    whatItDoes: "AI chatbot and helpdesk for support teams",
    tags: [
      { kind: "does", value: "customer support" },
      { kind: "pricing_unit", value: "credit" },
    ],
  },
  {
    id: "replydesk",
    name: "Replydesk",
    website: "replydesk.io",
    origin: "web",
    whatItDoes: "AI agent that answers SaaS support tickets",
    tags: [
      { kind: "does", value: "customer support" },
      { kind: "customer", value: "small businesses" },
      { kind: "pricing_unit", value: "resolution" },
    ],
  },
  {
    id: "newo",
    name: "Newo",
    website: "newo.ai",
    origin: "kb",
    whatItDoes: "AI receptionist that answers calls and chats",
    tags: [
      { kind: "does", value: "voice agent" },
      { kind: "customer", value: "small businesses" },
      { kind: "pricing_unit", value: "conversation" },
    ],
  },
  {
    id: "chatfuel",
    name: "Chatfuel",
    website: "chatfuel.com",
    origin: "kb",
    whatItDoes: "AI chat agents for sales and support on messaging apps",
    tags: [
      { kind: "does", value: "sales and support chat" },
      { kind: "customer", value: "agencies" },
      { kind: "pricing_unit", value: "credit" },
    ],
  },
];

/** Other candidates the founder can add or swap in, ranked by overlap. */
export const SPARES: Proposal[] = [
  {
    id: "helpwave",
    name: "Helpwave",
    website: "helpwave.app",
    origin: "web",
    whatItDoes: "AI inbox assistant for customer success teams",
    tags: [
      { kind: "does", value: "customer support" },
      { kind: "pricing_unit", value: "seat" },
    ],
  },
  {
    id: "sintra",
    name: "Sintra AI",
    website: "sintra.ai",
    origin: "kb",
    whatItDoes: "AI employees for small business tasks",
    tags: [
      { kind: "does", value: "AI employees" },
      { kind: "customer", value: "business owners" },
      { kind: "pricing_unit", value: "credit" },
    ],
  },
  {
    id: "parloa",
    name: "Parloa",
    website: "parloa.com",
    origin: "kb",
    whatItDoes: "AI voice agents for contact centres",
    tags: [
      { kind: "does", value: "voice agent" },
      { kind: "pricing_unit", value: "interaction" },
    ],
  },
  {
    id: "rasa",
    name: "Rasa",
    website: "rasa.com",
    origin: "kb",
    whatItDoes: "Platform for building conversational AI agents",
    tags: [
      { kind: "does", value: "agent platform" },
      { kind: "customer", value: "enterprise" },
    ],
  },
];

export const MAX_COMPETITORS = 5;

export function overlap(p: Proposal): Tag[] {
  return p.tags.filter((t) => PRODUCT_TAGS.some((m) => m.kind === t.kind && m.value === t.value));
}

export function overlapsOn(p: Proposal, kind: TagKind): Tag | undefined {
  return overlap(p).find((t) => t.kind === kind);
}

/** Shared list state for every variant: remove, add, replace, confirm. In memory only. */

export function useCompetitorList() {
  const [list, setList] = useState<Proposal[]>(PROPOSALS);
  const [confirmed, setConfirmed] = useState(false);
  const all = [...PROPOSALS, ...SPARES];
  const spares = all
    .filter((p) => !list.some((l) => l.id === p.id))
    .sort((a, b) => overlap(b).length - overlap(a).length);
  return {
    list,
    spares,
    confirmed,
    full: list.length >= MAX_COMPETITORS,
    remove: (id: string) => setList((l) => l.filter((p) => p.id !== id)),
    add: (id: string) =>
      setList((l) => {
        const p = all.find((x) => x.id === id);
        return p && l.length < MAX_COMPETITORS && !l.some((x) => x.id === id) ? [...l, p] : l;
      }),
    addCustom: (p: Proposal) =>
      setList((l) => (l.length < MAX_COMPETITORS && !l.some((x) => x.id === p.id) ? [...l, p] : l)),
    replace: (oldId: string, newId: string) =>
      setList((l) => {
        const p = all.find((x) => x.id === newId);
        return p ? l.map((x) => (x.id === oldId ? p : x)) : l;
      }),
    confirm: () => setConfirmed(true),
    edit: () => setConfirmed(false),
  };
}
