// What the main agent is doing while it proposes competitors (#32, variant B on `prototype-currency-progress`):
// a growing list of its steps in plain words. A finished step has a check and the time it started, a failed
// one a muted cross; the current one a spinner. The elapsed timer on top is counted here in the browser, from
// the run's start. A screen reader hears only the current step, in one short sentence.
import { Check, Loader, X } from "lucide-react";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";
import type { AgentStepEvent } from "./api";

const FIRST = "Reading your product description";

/** Seconds as m:ss. */
const clock = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

const since = (start: string, at: string | number) => (new Date(at).getTime() - Date.parse(start)) / 1000;

function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  return now;
}

interface Row {
  key: string;
  caption: string;
  state: "running" | "done" | "failed";
  /** Seconds from the run's start to the step's start. */
  at: number;
}

const SAID: Record<Row["state"], string> = { running: "In progress: ", done: "Done: ", failed: "Failed: " };

/** One row per tool call, in the order the calls started, done or failed once its end has streamed in. */
function rows(steps: AgentStepEvent[], startedAt: string): Row[] {
  const ended = new Map(steps.filter((s) => s.step !== "tool_start").map((s) => [s.tool_call, s.step]));
  const calls: Row[] = steps
    .filter((s) => s.step === "tool_start")
    .map((s) => ({
      key: `call-${s.tool_call}`,
      caption: s.caption,
      state:
        ended.get(s.tool_call) === "tool_failed" ? "failed" : ended.has(s.tool_call) ? "done" : "running",
      at: since(startedAt, s.at),
    }));
  // Before its first tool call the agent reads the description.
  const first: Row = { key: "first", caption: FIRST, state: calls.length > 0 ? "done" : "running", at: 0 };
  return [first, ...calls];
}

export function ProposalSteps({ steps, startedAt }: { steps: AgentStepEvent[]; startedAt: string }) {
  const now = useNow();
  const all = rows(steps, startedAt);
  const current = all.filter((r) => r.state === "running").at(-1);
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
          {clock(since(startedAt, now))}
        </span>
      </div>
      <output className="sr-only">{current ? `Now: ${current.caption}` : ""}</output>
      <ol aria-label="Steps" className="grid gap-2 border-l border-border pl-4">
        {all.map((row) => (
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
              {row.caption}
            </span>
            <span className="mt-0.5 font-mono text-[0.6875rem] tabular-nums text-muted-foreground">
              {clock(row.at)}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
