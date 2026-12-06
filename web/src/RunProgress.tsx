// The live progress view (#13): the main agent and the evaluator agent joined by a line. Claims travel along
// it (→ handed over, ← sent back), a plain caption says what just happened, and each claim's steps open in a
// pop-up. Labelled claims drop into the evidence matrix below, which the run page renders.
import { ArrowLeft, ArrowRight } from "lucide-react";
import { useState } from "react";
import { LabelTag } from "@/components/LabelTag";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import type { Claim, ProgressEvent } from "./api";
import { type ClaimProgress, claimProgress } from "./useRunProgress";

const AGENT_NAME = { main: "Main agent", evaluator: "Evaluator agent" } as const;

const ARROW = {
  handed: { symbol: "→", text: "Handed to the evaluator agent" },
  sentback: { symbol: "←", text: "Sent back to the main agent" },
} as const;

/** What a screen reader hears for the step the run is at. */
const SAID_STEP: Record<ProgressEvent["step"] | "start", string> = {
  start: "Starting: the main agent is reading the pricing pages.",
  found: "The main agent is reading the pricing pages.",
  handed: "The main agent is handing a claim to the evaluator agent.",
  checking: "The evaluator agent is checking a quote on the saved page.",
  sentback: "The evaluator agent sent a claim back to the main agent.",
  labelled: "The evaluator agent labelled a claim.",
};

/* ------------------------------------------------------------------ the two characters */

const stroke = {
  stroke: "currentColor",
  strokeWidth: 3,
  strokeLinecap: "round",
  strokeLinejoin: "round",
} as const;

/** The main agent: a round-cornered head, an antenna, and a magnifier for reading pages. */
function MainAgent({ busy }: { busy: boolean }) {
  return (
    <svg
      viewBox="0 0 96 96"
      aria-hidden="true"
      className={cn("w-full text-ink-strong", busy && "animate-agent-work")}
    >
      <ellipse cx="44" cy="90" rx="26" ry="3" className="fill-secondary" />
      <line x1="44" y1="10" x2="44" y2="22" {...stroke} />
      <circle cx="44" cy="8" r="4" className="fill-brand" />
      <rect x="14" y="22" width="60" height="56" rx="20" className="fill-background" {...stroke} />
      <circle cx="34" cy="48" r="4" className="fill-ink-strong" />
      <circle cx="54" cy="48" r="4" className="fill-ink-strong" />
      <path d="M38 60 q6 5 12 0" fill="none" {...stroke} />
      <circle cx="80" cy="62" r="9" className="fill-brand-soft" {...stroke} />
      <line x1="86" y1="69" x2="92" y2="76" {...stroke} strokeWidth={4} />
    </svg>
  );
}

/** The evaluator agent: the same head, round glasses, and a check badge for labelling. */
function EvaluatorAgent({ busy }: { busy: boolean }) {
  return (
    <svg
      viewBox="0 0 96 96"
      aria-hidden="true"
      className={cn("w-full text-ink-strong", busy && "animate-agent-work")}
    >
      <ellipse cx="52" cy="90" rx="26" ry="3" className="fill-secondary" />
      <rect x="22" y="22" width="60" height="56" rx="20" className="fill-background" {...stroke} />
      <path d="M34 22 l4 -10 l6 10" className="fill-background" {...stroke} />
      <path d="M60 22 l6 -10 l4 10" className="fill-background" {...stroke} />
      <circle cx="42" cy="48" r="8" className="fill-background" {...stroke} strokeWidth={2.5} />
      <circle cx="62" cy="48" r="8" className="fill-background" {...stroke} strokeWidth={2.5} />
      <line x1="50" y1="48" x2="54" y2="48" {...stroke} strokeWidth={2.5} />
      <circle cx="42" cy="48" r="2.5" className="fill-ink-strong" />
      <circle cx="62" cy="48" r="2.5" className="fill-ink-strong" />
      <path d="M46 63 q6 4 12 0" fill="none" {...stroke} />
      <circle cx="14" cy="64" r="10" className="fill-brand" />
      <path
        d="M9 64 l4 4 l7 -8"
        fill="none"
        stroke="white"
        strokeWidth={3}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/* ------------------------------------------------------------------ the stage */

interface Row extends ClaimProgress {
  claim: Claim | undefined;
}

const short = (r: Row) => r.claim?.company ?? "Claim";

function Stage({ rows, done, onOpen }: { rows: Row[]; done: boolean; onOpen: (id: string) => void }) {
  const atMain = rows.filter((r) => r.current.step === "found");
  const atEval = rows.filter((r) => r.current.step === "checking");
  const moving = rows.filter((r) => r.current.step === "handed" || r.current.step === "sentback");

  const held = (list: Row[]) => (
    <div className="flex min-h-7 flex-wrap justify-center gap-1">
      {list.map((r) => (
        <button
          key={r.claimId}
          type="button"
          tabIndex={-1}
          onClick={() => onOpen(r.claimId)}
          className="cursor-pointer rounded-sm border border-border bg-background px-1.5 py-px text-[11px] transition-colors hover:border-brand"
        >
          {short(r)}
        </button>
      ))}
    </div>
  );

  return (
    <div className="grid grid-cols-[72px_1fr_72px] items-start gap-3 sm:grid-cols-[112px_1fr_112px] sm:gap-6">
      <div className="grid justify-items-center gap-1.5">
        <MainAgent busy={atMain.length > 0 && !done} />
        <span className="text-center text-xs font-semibold text-ink-strong">Main agent</span>
        {held(atMain)}
      </div>

      <div aria-hidden="true" className="relative mt-[22px] h-16 sm:mt-[38px]">
        <div className="absolute inset-x-0 top-1/2 h-px bg-line-strong" />
        <div className="absolute left-0 top-1/2 size-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-ink-strong" />
        <div className="absolute right-0 top-1/2 size-2 translate-x-1/2 -translate-y-1/2 rounded-full bg-ink-strong" />
        {moving.map((r, n) => {
          const back = r.current.step === "sentback";
          return (
            <span
              // A new move restarts the trip along the line.
              key={`${r.claimId}-${r.current.id}`}
              className={cn(
                "absolute flex -translate-x-1/2 -translate-y-1/2 items-center gap-1 whitespace-nowrap rounded-sm border bg-background px-1.5 py-0.5 text-[11px] font-medium shadow-[0_2px_6px_-2px_oklch(0_0_0/0.2)]",
                back
                  ? "animate-travel-left border-dashed border-ink-strong text-ink-strong"
                  : "animate-travel-right border-brand text-brand-ink",
              )}
              style={{ top: `${(back ? 78 : 22) + (n % 2) * (back ? -10 : 10)}%` }}
            >
              {back ? <ArrowLeft className="size-3" /> : null}
              {short(r)}
              {r.claim ? (
                <span className="hidden text-muted-foreground sm:inline">{r.claim.value_text}</span>
              ) : null}
              {back ? null : <ArrowRight className="size-3" />}
            </span>
          );
        })}
      </div>

      <div className="grid justify-items-center gap-1.5">
        <EvaluatorAgent busy={atEval.length > 0 && !done} />
        <span className="text-center text-xs font-semibold text-ink-strong">Evaluator agent</span>
        {held(atEval)}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ one claim, in the list and the pop-up */

function ProgressRow({ row, onOpen }: { row: Row; onOpen: () => void }) {
  const arrow = row.agent && row.arrow ? ARROW[row.arrow] : null;
  return (
    <li data-agent={row.agent ?? "done"} data-step={row.current.step}>
      <button
        type="button"
        onClick={onOpen}
        className="grid w-full cursor-pointer grid-cols-[7.5rem_1.25rem_1fr_auto] items-center gap-2 px-4 py-2.5 text-left text-[0.8125rem] transition-colors hover:bg-muted"
      >
        <span className={cn("text-xs", row.agent ? "font-medium text-ink-strong" : "text-muted-foreground")}>
          {row.agent ? AGENT_NAME[row.agent] : "Done"}
        </span>
        {arrow ? (
          <span
            role="img"
            aria-label={arrow.text}
            className={cn(
              "text-center font-semibold",
              row.arrow === "handed" ? "text-brand" : "text-ink-strong",
            )}
          >
            {arrow.symbol}
          </span>
        ) : (
          <span />
        )}
        <span className="min-w-0 truncate">
          {row.claim ? <span className="font-semibold text-ink-strong">{row.claim.company} · </span> : null}
          {/* The plan and value, so two claims of one company with the same step do not look alike. */}
          {row.claim ? (
            <span className="text-ink-strong">
              {row.claim.plan ? `${row.claim.plan}: ` : ""}
              {row.claim.value_text} ·{" "}
            </span>
          ) : null}
          <span className={cn(row.current.step === "sentback" && "font-semibold text-ink-strong")}>
            {row.current.caption}
          </span>
        </span>
        {row.label ? <LabelTag label={row.label} /> : <span />}
      </button>
    </li>
  );
}

function ClaimDialog({ row, onClose }: { row: Row | null; onClose: () => void }) {
  const claim = row?.claim;
  return (
    <Dialog open={row !== null} onOpenChange={(o) => (o ? null : onClose())}>
      {row ? (
        <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogDescription className="text-xs">
              {claim ? [claim.company, claim.plan].filter(Boolean).join(" · ") : "What each agent did"}
            </DialogDescription>
            <DialogTitle className="text-lg text-ink-strong">
              {claim ? claim.value_text : `Claim ${row.claimId}`}
            </DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 text-[0.8125rem]">
            <LabelTag label={row.label} />
            {claim?.quote ? (
              <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-1.5 border-y border-border py-3">
                <dt className="text-muted-foreground">Quote</dt>
                <dd>“{claim.quote}”</dd>
              </dl>
            ) : null}
            <section aria-label="What happened" className="grid gap-2">
              <h3 className="font-semibold">What happened</h3>
              <ol className="grid">
                {row.events.map((e) => (
                  <li
                    key={e.id}
                    className={cn(
                      "border-b border-border py-1.5 last:border-b-0",
                      e.step === "sentback" && "font-semibold text-ink-strong",
                    )}
                  >
                    {e.step === "handed" || e.step === "sentback" ? `${ARROW[e.step].symbol} ` : ""}
                    {e.caption}
                  </li>
                ))}
              </ol>
            </section>
          </div>
        </DialogContent>
      ) : null}
    </Dialog>
  );
}

/* ------------------------------------------------------------------ the view */

export function RunProgress({
  events,
  claims,
  done = false,
}: {
  events: ProgressEvent[];
  claims: Claim[];
  /** The run has ended; the agents stop moving. */
  done?: boolean;
}) {
  const [openId, setOpenId] = useState<string | null>(null);
  const rows: Row[] = claimProgress(events).map((r) => ({
    ...r,
    claim: claims.find((c) => c.id === r.claimId),
  }));
  const labelled = rows.filter((r) => r.label).length;
  const last = events[events.length - 1];
  const lastRow = last ? rows.find((r) => r.claimId === last.claim_id) : undefined;
  const caption = done
    ? "Run finished. Every claim has a label and a source."
    : last
      ? `${lastRow?.claim ? `${lastRow.claim.company}: ` : ""}${last.caption}`
      : "Starting: the main agent is reading the pricing pages.";

  return (
    <section aria-label="Live progress" className="grid gap-6">
      <div className="grid gap-0.5">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">
          {done ? "Run finished" : "Reading pricing pages"}
        </h2>
        <p className="font-mono text-xs tabular-nums text-muted-foreground">
          {labelled} of {rows.length} claims labelled
        </p>
      </div>

      <div className="grid gap-5 rounded-lg border border-border bg-card px-4 py-6 sm:px-8">
        <Stage rows={rows} done={done} onOpen={setOpenId} />
        <p
          className={cn(
            "mx-auto min-h-6 max-w-[60ch] text-center text-[0.9375rem]",
            last?.step === "sentback" && !done ? "font-semibold text-ink-strong" : "text-foreground",
          )}
        >
          {caption}
        </p>
        {/* A screen reader hears the current step in plain words. The line depends on the step only, so it
            changes (and is read out) when the step changes, not on every claim or count. */}
        <output className="sr-only">{done ? "Run finished." : SAID_STEP[last?.step ?? "start"]}</output>
      </div>

      {rows.length ? (
        <div className="grid gap-2">
          <h3 className="text-sm font-semibold text-ink-strong">Claims</h3>
          <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-card">
            {rows.map((row) => (
              <ProgressRow key={row.claimId} row={row} onOpen={() => setOpenId(row.claimId)} />
            ))}
          </ul>
          <p className="text-xs text-muted-foreground">Click a claim to see what each agent did with it.</p>
        </div>
      ) : null}

      <ClaimDialog row={rows.find((r) => r.claimId === openId) ?? null} onClose={() => setOpenId(null)} />
    </section>
  );
}
