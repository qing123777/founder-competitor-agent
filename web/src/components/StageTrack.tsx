import { Check } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

export const STAGES = ["Choose competitors", "Check prices", "Your results"] as const;
export type Stage = 1 | 2 | 3;

/** What each stage's banner says as the run moves into it. */
const ARRIVED: Record<Stage, string> = {
  1: "Step 1 of 3 · Confirm who to compare against. Nothing gets priced until you do.",
  2: "Step 2 of 3 · Scout is reading each competitor's pricing page and checking every fact.",
  3: "Step 3 of 3 · Your results are ready. Every price links to its source.",
};

/**
 * The run's three stages as a step bar at the top of the run page (founder-view, owner's request
 * 2026-12-16): the founder sees where the run is, and when it moves on, the line fills to the next step,
 * that step pops, and a banner says what happens now, so the change of stage is felt, not just seen.
 * Opening a run already at a stage shows it still: the move plays only when the stage changes on the page.
 */
export function StageTrack({ stage }: { stage: Stage }) {
  const first = useRef(stage);
  const [moved, setMoved] = useState(false);
  useEffect(() => {
    if (stage !== first.current) setMoved(true);
  }, [stage]);

  return (
    <div className="grid gap-3">
      <nav aria-label="Run stages">
        <ol className="flex items-center gap-2 text-[0.8125rem]">
          {STAGES.map((name, i) => {
            const n = (i + 1) as Stage;
            const done = n < stage;
            const now = n === stage;
            return (
              <li key={name} className={cn("flex items-center gap-2", i > 0 && "min-w-0 flex-1")}>
                {i > 0 ? (
                  <span
                    aria-hidden="true"
                    className="relative h-0.5 min-w-4 flex-1 overflow-hidden rounded-full bg-line-strong"
                  >
                    <span
                      className="absolute inset-y-0 left-0 rounded-full bg-brand transition-[width] duration-700 ease-out"
                      style={{ width: n <= stage ? "100%" : "0%" }}
                    />
                  </span>
                ) : null}
                <span
                  aria-current={now ? "step" : undefined}
                  className={cn(
                    "flex shrink-0 items-center gap-1.5",
                    now
                      ? "font-semibold text-ink-strong"
                      : done
                        ? "text-ink-strong"
                        : "text-muted-foreground",
                  )}
                >
                  <span
                    // The key replays the pop when this step becomes the current one.
                    key={now && moved ? "now" : "still"}
                    className={cn(
                      "grid size-6 place-items-center rounded-full border font-mono text-[11px] transition-colors duration-300",
                      now
                        ? "border-brand bg-brand text-brand-foreground"
                        : done
                          ? "border-ink-strong bg-ink-strong text-background"
                          : "border-line-strong",
                      now && moved && "animate-stage-pop",
                    )}
                  >
                    {done ? <Check aria-hidden="true" className="size-3.5" strokeWidth={3} /> : n}
                  </span>
                  <span className={cn(!now && "hidden sm:inline")}>{name}</span>
                </span>
              </li>
            );
          })}
        </ol>
      </nav>
      {moved ? (
        <output
          key={stage}
          className="block animate-stage-in rounded-lg border border-brand/30 bg-brand-soft px-4 py-2.5 text-[0.8125rem] text-ink-strong"
        >
          {ARRIVED[stage]}
        </output>
      ) : null}
    </div>
  );
}
