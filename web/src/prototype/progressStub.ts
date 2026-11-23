// PROTOTYPE (throwaway). A scripted fake run for the #13 live progress variants: six claims, one sent back
// by the evaluator agent, one ending unknown. Times are seconds from the start of the run.
import { useEffect, useState } from "react";
import type { ClaimKind, Label } from "../api";

export type Step = "found" | "handed" | "checking" | "sentback" | "searching" | "labelled";

export interface ProtoEvent {
  t: number;
  step: Step;
  caption: string;
}

export interface ProtoClaim {
  id: string;
  company: string;
  plan: string;
  kind: ClaimKind;
  value: string;
  label: Label;
  reason: string | null;
  quote: string;
  source: string;
  citation: number;
  events: ProtoEvent[];
}

export const COMPANIES = ["Tidio", "YourGPT", "Replydesk", "Newo"];

const simple = (t0: number, found: string, labelled: string, checkFor = 1.6): ProtoEvent[] => [
  { t: t0, step: "found", caption: found },
  { t: t0 + 1, step: "handed", caption: "Handed to the evaluator agent" },
  { t: t0 + 1.6, step: "checking", caption: "Checking the quote on the saved page…" },
  { t: t0 + 1.6 + checkFor, step: "labelled", caption: labelled },
];

export const CLAIMS: ProtoClaim[] = [
  {
    id: "c1",
    company: "Tidio",
    plan: "Starter",
    kind: "price",
    value: "$29 / month",
    label: "verified",
    reason: null,
    quote: "Starter $29 /month",
    source: "tidio.com/pricing",
    citation: 1,
    events: simple(1, "Found a price: $29 / month", "Verified"),
  },
  {
    id: "c2",
    company: "Tidio",
    plan: "Growth",
    kind: "included",
    value: "250 conversations a month",
    label: "verified",
    reason: null,
    quote: "Up to 250 AI conversations per month",
    source: "tidio.com/pricing",
    citation: 2,
    events: simple(2.5, "Found what Growth includes: 250 conversations", "Verified"),
  },
  {
    id: "c3",
    company: "YourGPT",
    plan: "Basic",
    kind: "price",
    value: "$49 / month",
    label: "verified",
    reason: null,
    quote: "Basic — $49 billed monthly",
    source: "yourgpt.ai/pricing",
    citation: 3,
    events: [
      { t: 4, step: "found", caption: "Found a price: $49 / month" },
      { t: 5, step: "handed", caption: "Handed to the evaluator agent" },
      { t: 5.6, step: "checking", caption: "Checking the quote on the saved page…" },
      { t: 7.2, step: "sentback", caption: "Sent back: quote not on the page" },
      { t: 8.2, step: "searching", caption: "Searching again, round 2 of 3" },
      { t: 9.6, step: "found", caption: "Found it on the monthly tab: $49 / month" },
      { t: 10.6, step: "handed", caption: "Handed to the evaluator agent" },
      { t: 11.2, step: "checking", caption: "Checking the new quote…" },
      { t: 12.8, step: "labelled", caption: "Verified" },
    ],
  },
  {
    id: "c4",
    company: "Replydesk",
    plan: "Pay as you go",
    kind: "price",
    value: "$0.99 / resolution",
    label: "verified",
    reason: null,
    quote: "$0.99 per resolved conversation",
    source: "replydesk.io/pricing",
    citation: 4,
    events: simple(6, "Found a price: $0.99 / resolution", "Verified"),
  },
  {
    id: "c5",
    company: "Newo",
    plan: "Business",
    kind: "price",
    value: "No public price",
    label: "unknown",
    reason: "The page says “Contact sales”",
    quote: "Contact sales for Business pricing",
    source: "newo.ai/pricing",
    citation: 5,
    events: simple(8.5, "Newo's price page says “Contact sales”", "Unknown: no public price"),
  },
  {
    id: "c6",
    company: "YourGPT",
    plan: "All plans",
    kind: "basic",
    value: "“#1 AI support agent”",
    label: "company-claimed",
    reason: null,
    quote: "The #1 AI support agent for growing teams",
    source: "yourgpt.ai",
    citation: 6,
    events: simple(
      10.5,
      "Found a claim: “#1 AI support agent”",
      "Company-claimed: only YourGPT says it",
      1.4,
    ),
  },
];

export const RUN_END = 14.5;

export interface ClaimNow {
  claim: ProtoClaim;
  /** Events that have happened so far. */
  past: ProtoEvent[];
  current: ProtoEvent;
  /** Seconds since the current event. */
  since: number;
  /** 0..1 progress through the current event, until the next one. */
  frac: number;
  sentBack: boolean;
}

/** Each claim's state at time t; claims not found yet are left out. */
export function claimsAt(t: number): ClaimNow[] {
  const out: ClaimNow[] = [];
  for (const claim of CLAIMS) {
    const past = claim.events.filter((e) => e.t <= t);
    if (past.length === 0) continue;
    const current = past[past.length - 1];
    const next = claim.events[past.length];
    const since = t - current.t;
    const frac = next ? Math.min(1, since / (next.t - current.t)) : 1;
    out.push({ claim, past, current, since, frac, sentBack: past.some((e) => e.step === "sentback") });
  }
  return out;
}

/** The most recent events across all claims, newest first. */
export function recentEvents(t: number, n: number) {
  return CLAIMS.flatMap((c) => c.events.filter((e) => e.t <= t).map((e) => ({ ...e, claim: c })))
    .sort((a, b) => b.t - a.t)
    .slice(0, n);
}

export const isMain = (s: Step) => s === "found" || s === "searching";
export const isEval = (s: Step) => s === "checking";

/** A fake clock that runs the script on its own, with replay and pause. */
export function useRunClock() {
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => {
      setT((x) => {
        const n = Math.round((x + 0.1) * 10) / 10;
        if (n >= RUN_END) setPlaying(false);
        return Math.min(n, RUN_END);
      });
    }, 100);
    return () => clearInterval(id);
  }, [playing]);
  return {
    t,
    playing,
    done: t >= RUN_END,
    replay: () => {
      setT(0);
      setPlaying(true);
    },
    toggle: () => setPlaying((p) => !p),
  };
}

export const clock = (t: number) => `0:${String(Math.floor(t)).padStart(2, "0")}`;
