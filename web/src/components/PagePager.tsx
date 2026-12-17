import { ArrowLeft, ArrowRight } from "lucide-react";
import { STAGES, type Stage } from "./StageTrack";

/**
 * A finished run's way on at the end of each page: back to the stage before and on to the next, as cards
 * ("Next at bottom", picked by the owner on 2026-12-17 over arrows by the step bar, which sat too close to
 * the section bar).
 */
export function PagePager({ page, onPage }: { page: Stage; onPage: (page: Stage) => void }) {
  const back = page > 1 ? ((page - 1) as Stage) : null;
  const next = page < 3 ? ((page + 1) as Stage) : null;
  const card =
    "grid cursor-pointer gap-0.5 rounded-lg border border-border bg-card px-4 py-3 transition-colors hover:border-brand/40 hover:bg-brand-soft";
  return (
    <nav aria-label="Pages" className="mt-4 grid grid-cols-2 gap-3 border-t border-border pt-5">
      {back ? (
        <button type="button" onClick={() => onPage(back)} className={`${card} text-left`}>
          <span className="flex items-center gap-1 text-xs text-muted-foreground">
            <ArrowLeft aria-hidden="true" className="size-3.5" />
            Back
          </span>
          <span className="font-semibold text-ink-strong">
            {back}. {STAGES[back - 1]}
          </span>
        </button>
      ) : null}
      {next ? (
        <button
          type="button"
          onClick={() => onPage(next)}
          className={`${card} col-start-2 justify-items-end text-right`}
        >
          <span className="flex items-center gap-1 text-xs text-muted-foreground">
            Next
            <ArrowRight aria-hidden="true" className="size-3.5" />
          </span>
          <span className="font-semibold text-ink-strong">
            {next}. {STAGES[next - 1]}
          </span>
        </button>
      ) : null}
    </nav>
  );
}
