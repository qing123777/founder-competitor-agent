// Screen 3 mock (#13): the main agent and the evaluator agent joined by a line. Claims travel along it,
// a plain caption says what is happening, and labelled claims drop into the evidence matrix.
import { ArrowLeft, ArrowRight, Pause, Play, RotateCcw } from "lucide-react";
import { useState } from "react";
import type { ClaimKind } from "@/api";
import { LabelTag } from "@/components/LabelTag";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import {
  ACTOR,
  CLAIMS,
  type ClaimNow,
  COMPANIES,
  claimsAt,
  clock,
  latestEvent,
  type ScriptClaim,
  useRunClock,
} from "./progressScript";

const ROW_NAMES: Record<ClaimKind, string> = {
  price: "Plan price",
  included: "Included in the plan",
  basic: "Company facts",
};
const ROWS: ClaimKind[] = ["price", "included", "basic"];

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
      <circle cx="44" cy="8" r="4" className="fill-ink-strong" />
      <rect x="14" y="22" width="60" height="56" rx="20" className="fill-background" {...stroke} />
      <circle cx="34" cy="48" r="4" className="fill-ink-strong" />
      <circle cx="54" cy="48" r="4" className="fill-ink-strong" />
      <path d="M38 60 q6 5 12 0" fill="none" {...stroke} />
      <circle cx="80" cy="62" r="9" className="fill-background" {...stroke} />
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
      <circle cx="14" cy="64" r="10" className="fill-ink-strong" />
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

function Stage({ now, done, onOpen }: { now: ClaimNow[]; done: boolean; onOpen: (id: string) => void }) {
  const atMain = now.filter((n) => n.current.step === "found" || n.current.step === "searching");
  const atEval = now.filter((n) => n.current.step === "checking");
  const moving = now.filter((n) => n.current.step === "handed" || n.current.step === "sentback");

  const held = (list: ClaimNow[]) => (
    <div className="flex min-h-7 flex-wrap justify-center gap-1">
      {list.map((n) => (
        <button
          key={n.claim.id}
          type="button"
          onClick={() => onOpen(n.claim.id)}
          className="cursor-pointer rounded-sm border border-border bg-background px-1.5 py-px text-[11px] transition-colors hover:border-foreground"
        >
          {n.claim.company}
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

      <div className="relative mt-[22px] h-16 sm:mt-[38px]">
        <div aria-hidden="true" className="absolute inset-x-0 top-1/2 h-px bg-ink-strong" />
        <div
          aria-hidden="true"
          className="absolute left-0 top-1/2 size-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-ink-strong"
        />
        <div
          aria-hidden="true"
          className="absolute right-0 top-1/2 size-2 translate-x-1/2 -translate-y-1/2 rounded-full bg-ink-strong"
        />
        {moving.map((n) => {
          const back = n.current.step === "sentback";
          const x = back ? 1 - n.frac : n.frac;
          return (
            <button
              key={n.claim.id}
              type="button"
              onClick={() => onOpen(n.claim.id)}
              aria-label={`${n.claim.company}: ${back ? "sent back" : "handed over"}`}
              className={cn(
                "absolute flex -translate-x-1/2 -translate-y-1/2 cursor-pointer items-center gap-1 whitespace-nowrap rounded-sm border bg-background px-1.5 py-0.5 text-[11px] font-medium shadow-[0_2px_6px_-2px_oklch(0_0_0/0.2)] transition-[left] duration-100 ease-linear",
                back
                  ? "top-[80%] border-dashed border-ink-strong text-ink-strong"
                  : "top-[20%] border-ink-strong text-ink-strong",
              )}
              style={{ left: `${8 + x * 84}%` }}
            >
              {back ? <ArrowLeft aria-hidden="true" className="size-3" /> : null}
              {n.claim.company}
              <span className="hidden text-muted-foreground sm:inline">{n.claim.value}</span>
              {back ? null : <ArrowRight aria-hidden="true" className="size-3" />}
            </button>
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

/* ------------------------------------------------------------------ the matrix filling up */

function LiveMatrix({ now, onOpen }: { now: ClaimNow[]; onOpen: (id: string) => void }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full min-w-[52rem] table-fixed border-collapse text-left">
        <thead>
          <tr className="border-b border-border">
            <td className="sticky left-0 z-[1] w-32 bg-muted px-4 py-3" />
            {COMPANIES.map((c) => (
              <th key={c} scope="col" className="px-4 py-3 text-sm font-semibold text-ink-strong">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map((kind) => (
            <tr key={kind} className="border-b border-border last:border-b-0">
              <th
                scope="row"
                className="sticky left-0 z-[1] bg-muted px-4 py-4 align-top text-xs font-medium text-muted-foreground"
              >
                {ROW_NAMES[kind]}
              </th>
              {COMPANIES.map((company) => {
                const shown = now.filter(
                  (n) =>
                    n.claim.kind === kind && n.claim.company === company && n.current.step === "labelled",
                );
                return (
                  <td key={company} className="px-4 py-4 align-top">
                    {shown.length === 0 ? (
                      <span aria-hidden="true" className="block h-5 w-16 rounded-sm bg-muted" />
                    ) : null}
                    {shown.map((n) => (
                      <button
                        type="button"
                        key={n.claim.id}
                        onClick={() => onOpen(n.claim.id)}
                        className="-m-1.5 grid cursor-pointer justify-items-start gap-1.5 rounded-md p-1.5 text-left transition-colors hover:bg-muted animate-drop-in"
                      >
                        <span>
                          <span className="font-semibold text-ink-strong">{n.claim.value}</span>
                          <span className="ml-1.5 font-mono text-xs text-muted-foreground">
                            [{n.claim.citation}]
                          </span>
                        </span>
                        <LabelTag label={n.claim.label} />
                        {n.claim.reason ? (
                          <span className="text-xs text-muted-foreground">{n.claim.reason}</span>
                        ) : null}
                      </button>
                    ))}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ------------------------------------------------------------------ the claim pop-up */

function ClaimDialog({ claim, t, onClose }: { claim: ScriptClaim | null; t: number; onClose: () => void }) {
  const past = claim ? claim.events.filter((e) => e.t <= t) : [];
  const labelled = past.some((e) => e.step === "labelled");
  return (
    <Dialog open={claim !== null} onOpenChange={(o) => (o ? null : onClose())}>
      {claim ? (
        <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogDescription className="text-xs">
              {claim.company} · {claim.plan} · {ROW_NAMES[claim.kind]}
            </DialogDescription>
            <DialogTitle className="text-lg text-ink-strong">{claim.value}</DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 text-[0.8125rem]">
            <div className="flex flex-wrap items-center gap-2">
              <LabelTag label={labelled ? claim.label : null} />
              {labelled && claim.reason ? (
                <span className="text-muted-foreground">{claim.reason}</span>
              ) : null}
            </div>
            <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-1.5 border-y border-border py-3">
              <dt className="text-muted-foreground">Quote</dt>
              <dd>“{claim.quote}”</dd>
              <dt className="text-muted-foreground">Source</dt>
              <dd className="font-mono text-xs leading-5">
                {claim.source} <span className="text-muted-foreground">[{claim.citation}]</span>
              </dd>
            </dl>
            <section className="grid gap-2">
              <h3 className="font-semibold">What happened</h3>
              <ol className="grid gap-0">
                {past.map((e) => {
                  const who = ACTOR[e.step];
                  return (
                    <li
                      key={e.t}
                      className="grid grid-cols-[2.5rem_6.5rem_1fr] gap-2 border-b border-border py-1.5 last:border-b-0"
                    >
                      <span className="font-mono text-xs leading-5 text-muted-foreground">{clock(e.t)}</span>
                      <span className="text-xs leading-5 text-muted-foreground">
                        {who === "main" ? "Main agent" : "Evaluator agent"}
                      </span>
                      <span className={cn(e.step === "sentback" && "font-semibold text-ink-strong")}>
                        {e.caption}
                      </span>
                    </li>
                  );
                })}
              </ol>
            </section>
          </div>
        </DialogContent>
      ) : null}
    </Dialog>
  );
}

/* ------------------------------------------------------------------ the screen */

export function LiveProgress() {
  const c = useRunClock();
  const [openId, setOpenId] = useState<string | null>(null);
  const now = claimsAt(c.t);
  const labelled = now.filter((n) => n.current.step === "labelled").length;
  const last = latestEvent(c.t);
  const caption = c.done
    ? "Run finished. Every claim has a label and a source."
    : last
      ? `${last.claim.company}: ${last.caption}.`
      : "Starting: reading the pricing pages.";

  return (
    <section aria-label="Run progress" className="grid gap-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="grid gap-0.5">
          <h2 className="text-xl font-semibold tracking-tight text-ink-strong">
            {c.done ? "Run finished" : "Reading pricing pages"}
          </h2>
          <p className="font-mono text-xs tabular-nums text-muted-foreground">
            {clock(c.t)} · {labelled} of {CLAIMS.length} claims labelled
          </p>
        </div>
        <div className="flex gap-1">
          {!c.done ? (
            <Button type="button" variant="ghost" size="sm" onClick={c.toggle}>
              {c.playing ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
              {c.playing ? "Pause" : "Resume"}
            </Button>
          ) : null}
          <Button type="button" variant="outline" size="sm" onClick={c.replay}>
            <RotateCcw aria-hidden="true" />
            Replay
          </Button>
        </div>
      </div>

      <div className="grid gap-5 rounded-lg border border-border px-4 py-6 sm:px-8">
        <Stage now={now} done={c.done} onOpen={setOpenId} />
        <p
          aria-live="polite"
          className={cn(
            "mx-auto min-h-6 max-w-[60ch] text-center text-[0.9375rem]",
            last?.step === "sentback" && !c.done ? "font-semibold text-ink-strong" : "text-foreground",
          )}
        >
          {caption}
        </p>
      </div>

      <div className="grid gap-3">
        <h2 className="text-base font-semibold text-ink-strong">Evidence matrix</h2>
        <LiveMatrix now={now} onOpen={setOpenId} />
        <p className="text-xs text-muted-foreground">Click a claim to see what each agent did with it.</p>
      </div>

      <ClaimDialog
        claim={CLAIMS.find((x) => x.id === openId) ?? null}
        t={c.t}
        onClose={() => setOpenId(null)}
      />
    </section>
  );
}
