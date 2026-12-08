// A scripted fake run for the screen 3 preview (live progress, #41): four competitors read one after another,
// six facts, one sent back by the evaluator agent and fixed, one ending unknown. Times are seconds from the
// start of the search.
import { useEffect, useState } from "react";
import type { ClaimKind, Label, ProgressStep } from "@/api";

export interface ScriptClaim {
  id: string;
  company: string;
  plan: string;
  kind: ClaimKind;
  value: string;
  label: Label;
  reason: string | null;
  quote: string;
  citation: number;
  found: string;
  /** The evaluator agent's reason for sending it back once, if it does. */
  sentBack?: string;
}

export const COMPETITORS = [
  { name: "Tidio", page: "tidio.com/pricing" },
  { name: "YourGPT", page: "yourgpt.ai/pricing" },
  { name: "Replydesk", page: "replydesk.io/pricing" },
  { name: "Newo", page: "newo.ai/pricing" },
];

export const CLAIMS: ScriptClaim[] = [
  {
    id: "c1",
    company: "Tidio",
    plan: "Starter",
    kind: "price",
    value: "$29 / month",
    label: "verified",
    reason: null,
    quote: "Starter $29 /month",
    citation: 1,
    found: "Found a price: $29 / month",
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
    citation: 2,
    found: "Found what Growth includes: 250 conversations",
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
    citation: 3,
    found: "Found a price: $49 / month",
    sentBack: "the quote is not on the page",
  },
  {
    id: "c6",
    company: "YourGPT",
    plan: "All plans",
    kind: "basic",
    value: "“#1 AI support agent”",
    label: "company-claimed",
    reason: "Only YourGPT says it",
    quote: "The #1 AI support agent for growing teams",
    citation: 6,
    found: "Found a claim: “#1 AI support agent”",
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
    citation: 4,
    found: "Found a price: $0.99 / resolution",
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
    citation: 5,
    found: "Found a price: No public price",
  },
];

/** One thing that happens in the script: a step of the main agent's, or a fact's step. */
export type ScriptEvent =
  | {
      t: number;
      kind: "step";
      call: number;
      step: "tool_start" | "tool_done" | "competitor_done";
      caption: string;
      competitor: string;
    }
  | { t: number; kind: "claim"; claim: ScriptClaim; step: ProgressStep; caption: string };

const CHECKING = "Checking the quote on the saved page…";
const HANDED = "Handed to the evaluator agent";

/** The whole run, oldest first, as the prototype paces it. */
function script(): ScriptEvent[] {
  const out: ScriptEvent[] = [];
  let main = 0.5;
  let call = 0;
  const step = (
    t: number,
    s: "tool_start" | "tool_done" | "competitor_done",
    n: number,
    caption: string,
    competitor: string,
  ) => out.push({ t, kind: "step", call: n, step: s, caption, competitor });
  const fact = (t: number, claim: ScriptClaim, s: ProgressStep, caption: string) =>
    out.push({ t, kind: "claim", claim, step: s, caption });
  for (const comp of COMPETITORS) {
    const opening = ++call;
    step(main, "tool_start", opening, `Opening ${comp.page}`, comp.name);
    step(main + 2, "tool_done", opening, `Opening ${comp.page}`, comp.name);
    const reading = ++call;
    step(main + 2.2, "tool_start", reading, `Reading ${comp.page}`, comp.name);
    main += 3.5;
    let end = main;
    for (const c of CLAIMS.filter((x) => x.company === comp.name)) {
      main += 2;
      fact(main, c, "found", c.found);
      let handed = main + 0.7;
      fact(handed, c, "handed", HANDED);
      let checked = handed + 2.6;
      fact(handed + 1, c, "checking", CHECKING);
      if (c.sentBack) {
        fact(checked + 1, c, "sentback", `Sent back: ${c.sentBack}`);
        const again = checked + 4;
        fact(again, c, "found", `Found it on the monthly tab: ${c.value}`);
        handed = again + 0.7;
        fact(handed, c, "handed", HANDED);
        fact(handed + 1, c, "checking", CHECKING);
        checked = handed + 3.6;
        main = Math.max(main, again);
      }
      fact(checked + 1, c, "labelled", c.reason ? `${c.label}: ${c.reason}` : c.label);
      end = Math.max(end, checked + 1);
    }
    step(end + 0.3, "tool_done", reading, `Reading ${comp.page}`, comp.name);
    step(end + 0.5, "competitor_done", 0, "Done", comp.name);
    main = end + 0.8;
  }
  return out.sort((a, b) => a.t - b.t);
}

export const SCRIPT = script();
export const RUN_END = SCRIPT[SCRIPT.length - 1].t + 1;

/** A fake clock that plays the script, with pause and replay. `startedAt` is the wall-clock start. */
export function useRunClock() {
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [startedAt, setStartedAt] = useState(() => Date.now());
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
    startedAt,
    playing,
    done: t >= RUN_END,
    replay: () => {
      setT(0);
      setStartedAt(Date.now());
      setPlaying(true);
    },
    toggle: () => setPlaying((p) => !p),
  };
}

export const clock = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
