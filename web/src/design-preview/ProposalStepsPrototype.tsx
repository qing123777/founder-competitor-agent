// PROTOTYPE (throwaway, branch prototype-proposal-steps): three variants of the proposal-phase step list,
// switchable with ?variant=A|B|C on #/design-preview/steps. Asks: (1) each step's own timer ticks while it
// runs; (2) a "thinking" row whenever no tool call runs, so the list never looks finished while the agent
// works; (3) once the proposal is ready, the steps fold away into a closed disclosure.
import { Check, ChevronDown, ChevronLeft, ChevronRight, Loader, RotateCcw, Sparkles } from "lucide-react";
import { memo, useEffect, useState } from "react";
import { CompetitorProposal } from "@/CompetitorProposal";
import { cn } from "@/lib/utils";
import { stubApiProposal } from "./previewData";

/* ------------------------------------------------------------------ the scripted proposal */

interface ScriptStep {
  caption: string;
  start: number;
  end: number;
  thinking?: boolean;
}

// Seconds from the run's start. Calls 2+3 and 5+6 run in parallel, as the real agent does.
const SCRIPT: ScriptStep[] = [
  { caption: "Reading your product description", start: 0, end: 7, thinking: true },
  {
    caption: "Searching the company directory: AI customer support agent for online shops",
    start: 7,
    end: 8.5,
  },
  { caption: "Searching the company directory: support AI priced per resolution", start: 7.2, end: 9 },
  { caption: "Deciding what to look for next", start: 9, end: 13, thinking: true },
  {
    caption: "Searching the web: AI customer support agent ecommerce per resolved ticket",
    start: 13,
    end: 16,
  },
  { caption: "Searching the web: ecommerce helpdesk AI pricing per resolution", start: 13.3, end: 17 },
  { caption: "Ranking the closest competitors", start: 17, end: 24, thinking: true },
];
const READY = 24;

interface Row extends ScriptStep {
  running: boolean;
  /** Seconds shown on the row: running time so far, or the whole duration once done. */
  seconds: number;
}

function rowsAt(t: number): Row[] {
  return SCRIPT.filter((s) => s.start <= t).map((s) => ({
    ...s,
    running: t < s.end,
    seconds: Math.min(t, s.end) - s.start,
  }));
}

const clock = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

function useScriptClock() {
  const [start, setStart] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(id);
  }, []);
  return { t: (now - start) / 1000, replay: () => setStart(Date.now()) };
}

/* ------------------------------------------------------------------ shared bits */

function Timer({ seconds, strong }: { seconds: number; strong?: boolean }) {
  return (
    <span
      className={cn(
        "font-mono text-[0.6875rem] tabular-nums",
        strong ? "text-ink-strong" : "text-muted-foreground",
      )}
    >
      {clock(seconds)}
    </span>
  );
}

function StepIcon({ row }: { row: Row }) {
  if (!row.running) return <Check aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-ink-strong" />;
  if (row.thinking)
    return <Sparkles aria-hidden="true" className="mt-0.5 size-4 shrink-0 animate-pulse text-brand" />;
  return <Loader aria-hidden="true" className="mt-0.5 size-4 shrink-0 animate-spin text-brand" />;
}

function StepList({ rows }: { rows: Row[] }) {
  return (
    <ol aria-label="Steps" className="grid gap-2 border-l border-border pl-4">
      {rows.map((row) => (
        <li key={row.caption} className="flex animate-drop-in items-start gap-2.5 text-[0.875rem]">
          <StepIcon row={row} />
          <span
            className={cn(
              "min-w-0 flex-1 break-words",
              row.running ? "text-ink-strong" : "text-muted-foreground",
              row.thinking && "italic",
            )}
          >
            {row.caption}
          </span>
          <Timer seconds={row.seconds} strong={row.running} />
        </li>
      ))}
    </ol>
  );
}

const PROPOSAL = stubApiProposal();
const noop = () => {};

const Proposal = memo(function Proposal() {
  return (
    <div className="animate-drop-in">
      <CompetitorProposal proposal={PROPOSAL} onConfirm={noop} />
    </div>
  );
});

const summary = (rows: Row[]) => {
  const tools = rows.filter((r) => !r.thinking).length;
  return `${tools} searches`;
};

/* ------------------------------------------------------------------ A: one list, folds into a line */

function VariantA({ t }: { t: number }) {
  const rows = rowsAt(t);
  const ready = t >= READY;
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!ready) setOpen(false);
  }, [ready]);
  return (
    <div className="grid gap-8">
      <section className="grid max-w-2xl gap-3">
        {ready ? (
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            className="flex items-center gap-2 rounded-md text-left text-[0.8125rem] font-medium text-ink-strong hover:text-brand"
            aria-expanded={open}
          >
            {open ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
            <span className="flex-1">Found competitors · {summary(rows)}</span>
            <Timer seconds={READY} />
          </button>
        ) : (
          <div className="flex items-center justify-between gap-4">
            <h2 className="text-[0.8125rem] font-medium text-ink-strong">Finding competitors</h2>
            <Timer seconds={t} strong />
          </div>
        )}
        {!ready || open ? <StepList rows={rows} /> : null}
      </section>
      {ready ? <Proposal /> : null}
    </div>
  );
}

/* ------------------------------------------------------------------ B: the current step up front */

function VariantB({ t }: { t: number }) {
  const rows = rowsAt(t);
  const ready = t >= READY;
  const done = rows.filter((r) => !r.running);
  const now = rows.filter((r) => r.running);
  const [open, setOpen] = useState(false);
  return (
    <div className="grid gap-8">
      <section className="grid max-w-2xl gap-4 rounded-lg border border-border bg-card p-4">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-[0.8125rem] font-medium text-ink-strong">
            {ready ? "Found competitors" : "Finding competitors"}
          </h2>
          <Timer seconds={Math.min(t, READY)} strong={!ready} />
        </div>
        {!ready ? (
          <ul className="grid gap-2">
            {now.map((row) => (
              <li key={row.caption} className="flex items-start gap-3 text-base text-ink-strong">
                <StepIcon row={row} />
                <span className={cn("min-w-0 flex-1", row.thinking && "italic")}>{row.caption}</span>
                <Timer seconds={row.seconds} strong />
              </li>
            ))}
          </ul>
        ) : null}
        {done.length > 0 ? (
          <div className="grid gap-2">
            <button
              type="button"
              onClick={() => setOpen((o) => !o)}
              aria-expanded={open}
              className="flex items-center gap-1.5 text-left text-xs text-muted-foreground hover:text-ink-strong"
            >
              {open ? <ChevronDown className="size-3.5" /> : <ChevronRight className="size-3.5" />}
              {done.length} {done.length === 1 ? "step" : "steps"} done
            </button>
            {open ? <StepList rows={done} /> : null}
          </div>
        ) : null}
      </section>
      {ready ? <Proposal /> : null}
    </div>
  );
}

/* ------------------------------------------------------------------ C: a timeline that becomes a pill */

function VariantC({ t }: { t: number }) {
  const rows = rowsAt(t);
  const ready = t >= READY;
  const [open, setOpen] = useState(false);
  const total = Math.min(t, READY);
  const bar = (
    <div className="relative h-6 w-full overflow-hidden rounded bg-secondary">
      {rows.map((r) => (
        <div
          key={r.caption}
          title={`${r.caption} · ${clock(r.seconds)}`}
          className={cn(
            "absolute top-1 h-4 rounded-sm",
            r.thinking ? "bg-brand/30" : "bg-ink-strong/70",
            r.running && "animate-pulse",
          )}
          style={{
            left: `${(r.start / Math.max(total, 1)) * 100}%`,
            width: `${(r.seconds / Math.max(total, 1)) * 100}%`,
          }}
        />
      ))}
    </div>
  );
  if (!ready) {
    const current = rows.filter((r) => r.running).at(-1);
    return (
      <section className="grid max-w-2xl gap-3">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-[0.8125rem] font-medium text-ink-strong">Finding competitors</h2>
          <Timer seconds={t} strong />
        </div>
        {bar}
        {current ? (
          <p className="flex items-center gap-2 text-[0.875rem] text-ink-strong">
            <StepIcon row={current} />
            <span className={cn("flex-1", current.thinking && "italic")}>{current.caption}</span>
            <Timer seconds={current.seconds} strong />
          </p>
        ) : null}
        <StepList rows={rows} />
      </section>
    );
  }
  return (
    <div className="grid gap-4">
      <div className="relative flex justify-end">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs text-muted-foreground shadow-sm hover:text-ink-strong"
        >
          <Check className="size-3.5" /> Agent's steps · {clock(READY)}
          <ChevronDown className={cn("size-3.5 transition-transform", open && "rotate-180")} />
        </button>
        {open ? (
          <div className="absolute top-9 right-0 z-10 grid w-[34rem] gap-3 rounded-lg border border-border bg-card p-4 shadow-lg">
            {bar}
            <StepList rows={rows} />
          </div>
        ) : null}
      </div>
      <Proposal />
    </div>
  );
}

/* ------------------------------------------------------------------ switcher */

const VARIANTS = [
  { key: "A", name: "One list, folds into a line", C: VariantA },
  { key: "B", name: "Current step up front", C: VariantB },
  { key: "C", name: "Timeline, then a pill", C: VariantC },
] as const;

function readVariant() {
  const v = new URLSearchParams(window.location.search).get("variant") ?? "A";
  return VARIANTS.findIndex((x) => x.key === v) >= 0 ? v : "A";
}

export function ProposalStepsPrototype() {
  const [key, setKey] = useState(readVariant);
  const { t, replay } = useScriptClock();
  const at = VARIANTS.findIndex((v) => v.key === key);
  const go = (d: number) => {
    const next = VARIANTS[(at + d + VARIANTS.length) % VARIANTS.length].key;
    const url = new URL(window.location.href);
    url.searchParams.set("variant", next);
    window.history.replaceState(null, "", url);
    setKey(next);
    replay();
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.closest("input, textarea, [contenteditable]")) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  const V = VARIANTS[at].C;
  return (
    <>
      <div className="grid gap-1">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Evidence for your pricing</h2>
        <p className="text-[0.8125rem] text-muted-foreground">
          An AI customer support agent for online shops, priced per resolved ticket
        </p>
      </div>
      <V key={key} t={t} />
      {(import.meta as { env?: { DEV?: boolean } }).env?.DEV ? (
        <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-full bg-black px-3 py-1.5 text-sm text-white shadow-xl">
          <button type="button" aria-label="Previous variant" onClick={() => go(-1)} className="p-1">
            <ChevronLeft className="size-4" />
          </button>
          <span className="min-w-56 text-center">
            {key} ({VARIANTS[at].name})
          </span>
          <button type="button" aria-label="Next variant" onClick={() => go(1)} className="p-1">
            <ChevronRight className="size-4" />
          </button>
          <button
            type="button"
            aria-label="Replay"
            onClick={replay}
            className="ml-1 border-l border-white/30 p-1 pl-2"
          >
            <RotateCcw className="size-4" />
          </button>
        </div>
      ) : null}
    </>
  );
}
