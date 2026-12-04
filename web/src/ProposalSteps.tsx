// What the main agent is doing while it proposes competitors (#32, variant B on `prototype-currency-progress`):
// a growing list of its steps in plain words. A finished step has a check and the time it started; the
// current one a spinner. The elapsed timer on top is counted here in the browser, from the run's start.
import { Check, Loader } from "lucide-react";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";
import type { AgentStepEvent } from "./api";

const FIRST = "Reading your product description";
const BETWEEN = "Choosing the next step";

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
  done: boolean;
  /** Seconds from the run's start to the step's start; none for the step the agent has not named yet. */
  at: number | null;
}

/** One row per tool call, in the order the calls started, done once its end has streamed in. */
function rows(steps: AgentStepEvent[], startedAt: string): Row[] {
  const finished = new Set(steps.filter((s) => s.step === "tool_done").map((s) => s.tool_call));
  const calls: Row[] = steps
    .filter((s) => s.step === "tool_start")
    .map((s) => ({
      key: `call-${s.tool_call}`,
      caption: s.caption,
      done: finished.has(s.tool_call),
      at: since(startedAt, s.at),
    }));
  // Before its first tool call the agent reads the description; between calls its model chooses the next.
  const first: Row = { key: "first", caption: FIRST, done: calls.length > 0, at: 0 };
  const between: Row[] =
    calls.length > 0 && calls.every((c) => c.done)
      ? [{ key: "between", caption: BETWEEN, done: false, at: null }]
      : [];
  return [first, ...calls, ...between];
}

export function ProposalSteps({ steps, startedAt }: { steps: AgentStepEvent[]; startedAt: string }) {
  const now = useNow();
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
      <ol aria-label="Steps" aria-live="polite" className="grid gap-2 border-l border-border pl-4">
        {rows(steps, startedAt).map((row) => (
          <li key={row.key} className="flex animate-drop-in items-start gap-2.5 text-[0.875rem]">
            {row.done ? (
              <Check aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-ink-strong" />
            ) : (
              <Loader aria-hidden="true" className="mt-0.5 size-4 shrink-0 animate-spin text-brand" />
            )}
            <span
              className={cn(
                "min-w-0 flex-1 break-words",
                row.done ? "text-muted-foreground" : "text-ink-strong",
              )}
            >
              <span className="sr-only">{row.done ? "Done: " : "In progress: "}</span>
              {row.caption}
            </span>
            {row.at === null ? null : (
              <span className="mt-0.5 font-mono text-[0.6875rem] tabular-nums text-muted-foreground">
                {clock(row.at)}
              </span>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
