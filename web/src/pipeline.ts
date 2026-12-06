// Where the run's work is, for the pipeline stage of the run page (#41, variant C on branch
// `prototype-agent-handoff`): what each agent does now, each competitor's step, and where each fact slip sits
// (found, waiting in line, on the evaluator's desk, or landed in the evidence table). Pure functions over the
// streamed events, so the view only draws them.
import type { AgentStepEvent, Claim, ProgressEvent } from "./api";
import { ROW_NAMES, ROW_ORDER, type Row, rowOf } from "./rows";
import { type ClaimProgress, claimProgress } from "./useRunProgress";

/** `skipped`: the run ended before this competitor was checked (its note says why). */
export type Phase = "waiting" | "finding" | "reading" | "checking" | "done" | "skipped";

export const PHASE_NAME: Record<Phase, string> = {
  waiting: "Waiting",
  finding: "Finding the page",
  reading: "Reading",
  checking: "Checking facts",
  done: "Done",
  skipped: "Not checked",
};
/** The four steps a competitor goes through, after waiting. */
export const PHASES: Phase[] = ["finding", "reading", "checking", "done"];

export interface CompetitorStep {
  name: string;
  phase: Phase;
  /** Facts found for it so far, and how many of them have a label. */
  found: number;
  checked: number;
  /** Its search has begun. */
  started: boolean;
  /** The competitor the agents work on right now. */
  current: boolean;
  /** How its search ended when that was not "Done", such as "Not checked: tool call limit reached". */
  note: string | null;
}

/** Where a fact slip sits. */
export type Place = "tray" | "queue" | "desk" | "cell";

export interface Slip extends ClaimProgress {
  claim: Claim | undefined;
  competitor: string;
  place: Place;
  /** The row of the evidence table it lands in, when its claim is known. */
  row: Row | null;
  /** Sent back by the evaluator agent: the reason, from the event's caption. */
  sentBack: string | null;
  /** Its label was just stamped on (shown on the desk for a moment before it lands). */
  stamped: boolean;
}

export interface Pipeline {
  competitors: CompetitorStep[];
  /** What the main agent and the evaluator agent do now, in plain words, and whether they are busy. */
  main: { text: string; busy: boolean };
  evaluator: { text: string; busy: boolean };
  slips: Slip[];
  /** The rows of the evidence table that have a fact, in the matrix's order. */
  rows: Row[];
  counts: { handed: number; sentBack: number; landed: number; checked: number };
  /** When the search began (the first step with a competitor, or the first claim event), and its last event.
   * The live timer and the summary both count from `startedAt`. */
  startedAt: string | null;
  lastAt: string | null;
}

const isSearchStep = (s: AgentStepEvent) => Boolean(s.competitor) && s.step !== "competitor_done";

/** When the price search began: its first step with a competitor, or its first claim event. The live timer,
 * the "Finished in" summary and the usage card (#43) all count from here. */
export function searchStartedAt(steps: AgentStepEvent[], events: ProgressEvent[]): string | null {
  const first = [...steps.filter(isSearchStep), ...events].sort((a, b) => a.id - b.id)[0];
  return first?.at ?? null;
}

/** Each search step's start event that has not ended yet, by tool call. */
function openSteps(steps: AgentStepEvent[]): AgentStepEvent[] {
  const ended = new Set(steps.filter((s) => s.step !== "tool_start").map((s) => s.tool_call));
  return steps.filter((s) => s.step === "tool_start" && !ended.has(s.tool_call));
}

const factName = (claim: Claim | undefined) => (claim ? ROW_NAMES[rowOf(claim)].toLowerCase() : "fact");
const whose = (slip: Slip) => `${slip.competitor}'s ${factName(slip.claim)}`;

/**
 * @param fresh whether an event came in a moment ago: a just-labelled or just-sent-back slip stays on the
 *   desk for that moment, so the founder sees the stamp or the reason before it moves on.
 */
export function pipeline({
  steps,
  events,
  claims,
  competitors,
  done,
  fresh = () => false,
}: {
  steps: AgentStepEvent[];
  events: ProgressEvent[];
  claims: Claim[];
  competitors: string[];
  done: boolean;
  fresh?: (eventId: number) => boolean;
}): Pipeline {
  const search = steps.filter(isSearchStep);
  const open = openSteps(search);
  const ended = new Map(
    steps.filter((s) => s.step === "competitor_done").map((s) => [s.competitor ?? "", s.caption]),
  );
  const byId = new Map(claims.map((c) => [c.id, c]));

  const slips: Slip[] = claimProgress(events).map((p) => {
    const claim = byId.get(p.claimId);
    // The competitor whose search found it: the same key as its steps and its step card.
    const competitor = p.events.find((e) => e.competitor)?.competitor ?? claim?.company ?? "";
    const step = p.current.step;
    const recent = fresh(p.current.id);
    const place: Place =
      step === "labelled"
        ? recent && p.events.length > 1
          ? "desk"
          : "cell"
        : step === "checking" || (step === "sentback" && recent)
          ? "desk"
          : step === "handed"
            ? "queue"
            : "tray";
    return {
      ...p,
      claim,
      competitor,
      place,
      row: claim ? rowOf(claim) : null,
      sentBack: step === "sentback" ? p.current.caption : null,
      stamped: step === "labelled" && recent,
    };
  });

  // Competitors in the order confirmed, then any the events name that were not (a run on a bare page).
  const names = [...competitors];
  for (const n of [...search.map((s) => s.competitor), ...ended.keys(), ...slips.map((s) => s.competitor)]) {
    if (n && !names.includes(n)) names.push(n);
  }
  const latest = [...search, ...events].sort((a, b) => b.id - a.id)[0];
  const latestCompetitor =
    latest?.competitor ?? (latest ? slips.find((s) => s.claimId === latest.claim_id)?.competitor : null);

  const competitorSteps: CompetitorStep[] = names.map((name) => {
    const own = search.filter((s) => s.competitor === name);
    const ownOpen = open.filter((s) => s.competitor === name);
    const facts = slips.filter((s) => s.competitor === name);
    const checked = facts.filter((s) => s.label).length;
    const checking = facts.some((s) => !s.label && s.current.step !== "found");
    const end = ended.get(name);
    const started = own.length > 0 || facts.length > 0 || end !== undefined;
    let phase: Phase;
    let note: string | null = null;
    // Done only once its search has really ended: between its pages it may look idle.
    if (end !== undefined) {
      phase = end.startsWith("Not checked") ? "skipped" : "done";
      note = phase === "skipped" ? end : null;
    } else if (done) {
      phase = "skipped"; // the run ended before this competitor's search did
      note = "Not checked: the run ended first";
    } else if (!started) phase = "waiting";
    else if (checking) phase = "checking";
    else if (ownOpen.length) {
      const first = own.find((s) => s.step === "tool_start");
      const onlyFirst = ownOpen.length === 1 && ownOpen[0].tool_call === first?.tool_call;
      phase = onlyFirst && facts.length === 0 ? "finding" : "reading";
    } else phase = "checking"; // between its pages: the facts it found are checked, or cross-checked
    return {
      name,
      phase,
      found: facts.length,
      checked,
      started,
      current: !done && name === latestCompetitor && end === undefined,
      note,
    };
  });

  // The main agent: its newest open step, or the newest fact it found or got back, whichever came last.
  const mainNews = [
    ...open,
    ...slips.filter((s) => s.current.step === "found" || s.current.step === "sentback").map((s) => s.current),
  ].sort((a, b) => b.id - a.id)[0];
  const mainSlip =
    mainNews && "claim_id" in mainNews && mainNews.claim_id
      ? slips.find((s) => s.claimId === mainNews.claim_id)
      : undefined;
  const mainText = done
    ? "Finished"
    : mainSlip
      ? mainSlip.current.step === "sentback"
        ? `Fixing ${whose(mainSlip)}, sent back`
        : `Found ${whose(mainSlip)}: ${mainSlip.claim?.value_text ?? mainSlip.current.caption}`
      : mainNews
        ? mainNews.caption
        : "Starting the search";

  // The evaluator agent: the facts on its desk, or what it last did.
  const onDesk = slips.filter((s) => s.current.step === "checking");
  const waiting = slips.filter((s) => s.place === "queue");
  const lastEval = [...events].reverse().find((e) => e.step === "labelled" || e.step === "sentback");
  const lastEvalSlip = lastEval ? slips.find((s) => s.claimId === lastEval.claim_id) : undefined;
  const evalText = done
    ? "Finished"
    : onDesk.length === 1
      ? `Checking ${whose(onDesk[0])} against the saved page`
      : onDesk.length > 1
        ? `Checking ${onDesk.length} facts against their saved pages`
        : lastEval && lastEvalSlip
          ? lastEval.step === "sentback"
            ? `Sent ${whose(lastEvalSlip)} back: ${lastEval.caption.replace(/^Sent back: /, "")}`
            : `Labelled ${whose(lastEvalSlip)} ${lastEval.label}`
          : "Waiting for the first fact";

  const landed = slips.filter((s) => s.place === "cell");
  const present = new Set(slips.map((s) => s.row).filter((r): r is Row => r !== null));
  const timed = [...search, ...events].sort((a, b) => a.id - b.id);

  return {
    competitors: competitorSteps,
    main: { text: mainText, busy: !done && (open.length > 0 || slips.some((s) => s.agent === "main")) },
    evaluator: { text: evalText, busy: !done && onDesk.length + waiting.length > 0 },
    slips,
    rows: ROW_ORDER.filter((r) => present.has(r)),
    counts: {
      handed: events.filter((e) => e.step === "handed").length,
      sentBack: events.filter((e) => e.step === "sentback").length,
      landed: landed.length,
      checked: slips.filter((s) => s.label).length,
    },
    startedAt: searchStartedAt(steps, events),
    lastAt: timed.at(-1)?.at ?? null,
  };
}
