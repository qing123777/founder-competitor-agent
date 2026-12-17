// What the main agent is doing while it proposes competitors (#32; timers, thinking rows and the fold picked on
// `prototype-proposal-steps`, variant A): a growing list of its steps in plain words. Each row counts its own
// time while it runs and keeps how long it took. While no tool call runs, the agent is thinking, which is a row
// too, so the list never looks finished while the agent works. A finished step has a check, a failed one a
// muted cross, the current one a spinner and running light. Once the proposal is ready (`readyAt`), the list
// folds into one closed line with the total time; a click opens it. A screen reader hears only the current
// step, in one short sentence.
import { Check, ChevronRight, Loader, X } from "lucide-react";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";
import type { AgentStepEvent } from "./api";

const FIRST = "Reading your product description";
const THINKING = "Deciding what to do next";

/** Seconds as m:ss. */
const clock = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

const ms = (at: string) => Date.parse(at);

function useNow(ticking: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!ticking) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [ticking]);
  return now;
}

interface Row {
  key: string;
  caption: string;
  state: "running" | "done" | "failed";
  /** When the step started and ended (ms); `end` is null while it runs. */
  start: number;
  end: number | null;
}

const SAID: Record<Row["state"], string> = { running: "In progress: ", done: "Done: ", failed: "Failed: " };

/** The agent's steps in the order they started: one row per tool call, and a thinking row for each stretch
 * with no tool call running (from the run's start, and after the last of any calls running together ends).
 * Once `readyAt` is set, whatever still runs ends then. */
function rows(steps: AgentStepEvent[], startedAt: string, readyAt: number | null): Row[] {
  const out: Row[] = [];
  const calls = new Map<number, Row>();
  let thinking: Row | null = {
    key: "think-0",
    caption: FIRST,
    state: "running",
    start: ms(startedAt),
    end: null,
  };
  out.push(thinking);
  for (const s of steps) {
    if (s.tool_call === null) continue;
    const at = ms(s.at);
    if (s.step === "tool_start") {
      if (thinking) {
        thinking.state = "done";
        thinking.end = at;
        thinking = null;
      }
      const row: Row = {
        key: `call-${s.tool_call}`,
        caption: s.caption,
        state: "running",
        start: at,
        end: null,
      };
      calls.set(s.tool_call, row);
      out.push(row);
    } else {
      const row = calls.get(s.tool_call);
      if (!row) continue;
      row.state = s.step === "tool_failed" ? "failed" : "done";
      row.end = at;
      if (!thinking && [...calls.values()].every((r) => r.state !== "running")) {
        thinking = { key: `think-${s.id}`, caption: THINKING, state: "running", start: at, end: null };
        out.push(thinking);
      }
    }
  }
  if (readyAt !== null) {
    // The proposal is ready, so every step has ended, even a call whose end never streamed.
    for (const row of out) {
      if (row.state !== "running") continue;
      row.state = "done";
      row.end = readyAt;
    }
  }
  return out;
}

function StepList({ list, now }: { list: Row[]; now: number }) {
  return (
    <ol aria-label="Steps" className="grid gap-2 border-l border-border pl-4">
      {list.map((row) => (
        <li key={row.key} className="flex animate-drop-in items-start gap-2.5 text-[0.875rem]">
          {row.state === "done" ? (
            <Check aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-ink-strong" />
          ) : row.state === "failed" ? (
            <X aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
          ) : (
            <Loader aria-hidden="true" className="mt-0.5 size-4 shrink-0 animate-spin text-brand" />
          )}
          <span
            className={cn(
              "min-w-0 flex-1 break-words",
              row.state === "running" ? "text-ink-strong" : "text-muted-foreground",
            )}
          >
            <span className="sr-only">{SAID[row.state]}</span>
            <span className={row.state === "running" ? "run-shimmer" : undefined}>{row.caption}</span>
          </span>
          <span
            className={cn(
              "mt-0.5 font-mono text-[0.6875rem] tabular-nums",
              row.state === "running" ? "text-ink-strong" : "text-muted-foreground",
            )}
          >
            {clock(((row.end ?? now) - row.start) / 1000)}
          </span>
        </li>
      ))}
    </ol>
  );
}

export function ProposalSteps({
  steps,
  startedAt,
  readyAt = null,
  competitors = 0,
  outsideScope = false,
  paused = false,
}: {
  steps: AgentStepEvent[];
  startedAt: string;
  /** When the proposal was ready (ISO time): the steps then fold away. */
  readyAt?: string | null;
  /** How many competitors were proposed, for the folded line. */
  competitors?: number;
  /** The scope gate stopped the run before any search: the folded line must not read as a search that found
   * nothing. */
  outsideScope?: boolean;
  /** The server is out of reach (#48): the timers stop rather than count on for a run that may be gone. */
  paused?: boolean;
}) {
  const ready = readyAt === null ? null : ms(readyAt);
  const now = useNow(ready === null && !paused);
  const [open, setOpen] = useState(false);
  const all = rows(steps, startedAt, ready);
  const current = all.filter((r) => r.state === "running").at(-1);
  const elapsed = clock(((ready ?? now) - ms(startedAt)) / 1000);

  if (ready !== null) {
    return (
      <section aria-label="Finding competitors" className="grid max-w-2xl gap-3">
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
          className="flex items-center gap-2 rounded-md text-left text-[0.8125rem] font-medium text-ink-strong hover:text-brand-ink"
        >
          <ChevronRight
            aria-hidden="true"
            className={cn("size-4 shrink-0 transition-transform duration-200", open && "rotate-90")}
          />
          <span className="flex-1">
            {outsideScope ? "No search run" : competitors > 0 ? "Found competitors" : "No competitors found"}{" "}
            · {all.length} {all.length === 1 ? "step" : "steps"}
          </span>
          <span className="font-mono text-xs font-normal tabular-nums text-muted-foreground">{elapsed}</span>
        </button>
        {open ? <StepList list={all} now={now} /> : null}
      </section>
    );
  }

  return (
    <section aria-labelledby="proposal-steps" className="grid max-w-2xl gap-3">
      <div className="flex items-center justify-between gap-4">
        <h2 id="proposal-steps" className="text-[0.8125rem] font-medium text-ink-strong">
          Finding competitors
        </h2>
        <span
          role="timer"
          aria-label="Elapsed time"
          className="font-mono text-xs tabular-nums text-muted-foreground"
        >
          {elapsed}
        </span>
      </div>
      <output className="sr-only">{current ? `Now: ${current.caption}` : ""}</output>
      <StepList list={all} now={now} />
    </section>
  );
}
