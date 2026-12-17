// The live progress of the price search (#13), as a pipeline (#41, variant C on branch
// `prototype-agent-handoff`, picked by the owner on 2026-12-06): what each agent does now, a step card per
// competitor, then three stations. 1: the main agent finds facts, each a slip in its tray. 2: the evaluator
// agent checks each one on its desk (real runs check several at once) and stamps a label on it, or sends it
// back with a reason. 3: the labelled fact lands in its cell of a small evidence table. Clicking a slip or a
// cell opens the fact's source. When the run ends while the page is open, a short "wrapping up" bar fills,
// the stage slides away and a "Your results are ready" banner slides in; the evidence matrix below is the
// place to read the results.
import { ArrowDown, ArrowLeft, ArrowRight, ChevronRight, CircleCheck, Table2 } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { LabelTag } from "@/components/LabelTag";
import { SectionNumber } from "@/components/SectionBar";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { AgentAvatar } from "./AgentAvatar";
import { type AgentStepEvent, type Claim, getSavedPage, type ProgressEvent } from "./api";
import { CitationPanel } from "./CitationPanel";
import { type CompetitorStep, PHASE_NAME, PHASES, type Pipeline, pipeline, type Slip } from "./pipeline";
import { ROW_NAMES } from "./rows";
import { useGlide } from "./useGlide";

/** How long a just-labelled or just-sent-back slip stays on the desk before it moves on. */
export const DWELL_MS = 1100;
/** An event this old (by the server's clock) when it streams in is a replay, such as after a reload. */
const REPLAY_MS = 10_000;
const TRAY_MAX = 4;
const QUEUE_MAX = 3;
const DESK_MAX = 3;
const CELL_MAX = 2;
/** How long the "wrapping up" bar fills after the run ends, so the last facts land before the stage goes. */
export const WRAP_MS = 2600;
/** The stage's fade and slide up once wrapped up. */
export const FOLD_MS = 650;
/** The results banner's slide in from above. */
const ENTER_MS = 750;

/** What a screen reader hears for the step the run is at. */
const SAID_STEP: Record<ProgressEvent["step"] | "start", string> = {
  start: "Starting: the main agent is opening the pricing pages.",
  found: "The main agent found a fact.",
  handed: "The main agent is handing a fact to the evaluator agent.",
  checking: "The evaluator agent is checking a fact on the saved page.",
  sentback: "The evaluator agent sent a fact back to the main agent.",
  labelled: "The evaluator agent labelled a fact.",
};

/** Seconds as m:ss. */
export const clock = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

/** Whether each event streamed in a moment ago. Events already there when the view opens, and replayed old
 * ones, never are. Renders again when the newest moment is over. */
function useFresh(events: ProgressEvent[]): (id: number) => boolean {
  const seen = useRef<Map<number, number> | null>(null);
  const [, setTick] = useState(0);
  const now = Date.now();
  if (seen.current === null) seen.current = new Map(events.map((e) => [e.id, Number.NEGATIVE_INFINITY]));
  for (const e of events) {
    if (seen.current.has(e.id)) continue;
    const replay = now - Date.parse(e.at) > REPLAY_MS;
    seen.current.set(e.id, replay ? Number.NEGATIVE_INFINITY : now);
  }
  const ends = [...seen.current.values()].map((t) => t + DWELL_MS).filter((t) => t > now);
  const next = ends.length ? Math.min(...ends) : null;
  useEffect(() => {
    if (next === null) return;
    const id = setTimeout(() => setTick((n) => n + 1), next - Date.now() + 20);
    return () => clearTimeout(id);
  }, [next]);
  return (id) => now - (seen.current?.get(id) ?? Number.NEGATIVE_INFINITY) < DWELL_MS;
}

/** The elapsed time since the search began, counted here in the browser. */
function Elapsed({ since, paused }: { since: string | null; paused: boolean }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (paused) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [paused]);
  return (
    <span
      role="timer"
      aria-label="Elapsed time"
      className="ml-auto font-mono text-[0.8125rem] tabular-nums text-ink-strong"
    >
      {clock(since ? (now - Date.parse(since)) / 1000 : 0)}
    </span>
  );
}

/** A line of text that fades in when it changes; with `shimmer`, light runs over it while it is going on. */
const Swap = ({ text, className, shimmer }: { text: string; className?: string; shimmer?: boolean }) => (
  <span key={text} className={cn("animate-swap-in", className)}>
    {shimmer ? <span className="run-shimmer">{text}</span> : text}
  </span>
);

/* ------------------------------------------------------------------ slips and cells */

const factOf = (slip: Slip) => (slip.row ? ROW_NAMES[slip.row] : "Fact");
const shownValue = (slip: Slip) => slip.claim?.value_text ?? slip.current.caption;
const stateOf = (slip: Slip) =>
  slip.label ?? (slip.sentBack ? "sent back" : slip.place === "desk" ? "being checked" : "not checked yet");
/** What a slip or a cell says to a screen reader: the same words wherever the fact is. */
const factLabel = (slip: Slip) =>
  `${slip.competitor}${slip.claim?.plan ? ` ${slip.claim.plan}` : ""}, ${factOf(slip).toLowerCase()}: ${shownValue(slip)}. ${stateOf(slip)}. Open its source`;
/** An outdated value is struck through, as in the matrix. */
const valueLook = (slip: Slip) =>
  slip.label === "outdated" && "font-normal text-muted-foreground line-through";

function SlipCard({ slip, onOpen }: { slip: Slip; onOpen: (claimId: string) => void }) {
  const { claim } = slip;
  const body = (
    <>
      <span className="block truncate">
        <span className="font-semibold text-ink-strong">{slip.competitor || "A competitor"}</span>
        {claim?.plan ? <span className="text-muted-foreground"> · {claim.plan}</span> : null}
      </span>
      <span className="block text-muted-foreground">{factOf(slip)}</span>
      <span
        className={cn(
          "mt-0.5 block break-words text-[0.8125rem] font-semibold text-ink-strong",
          valueLook(slip),
        )}
      >
        {shownValue(slip)}
      </span>
      {slip.sentBack ? (
        <span className="mt-1 block border-t border-dashed border-line-strong pt-1 text-foreground">
          {slip.sentBack}
        </span>
      ) : slip.label || slip.place === "desk" ? (
        <span className="mt-1.5 flex min-h-5 items-center">
          <LabelTag
            key={slip.label ?? "checking"}
            label={slip.label}
            className={cn(slip.stamped && "animate-stamp")}
          />
        </span>
      ) : null}
    </>
  );
  const look = cn(
    "block w-full max-w-[13rem] rounded-md border bg-card px-2.5 py-2 text-left text-xs leading-snug shadow-[0_4px_14px_-8px_rgb(0_0_0/0.25)]",
    slip.sentBack ? "border-dashed border-ink-strong" : "border-border",
  );
  return claim ? (
    <button
      type="button"
      data-glide={slip.claimId}
      className={cn(look, "cursor-pointer transition-colors hover:border-line-strong")}
      aria-label={factLabel(slip)}
      onClick={() => onOpen(slip.claimId)}
    >
      {body}
    </button>
  ) : (
    <div data-glide={slip.claimId} className={look}>
      {body}
    </div>
  );
}

function Stack({
  slips,
  max,
  newest = false,
  more,
  empty,
  onOpen,
}: {
  slips: Slip[];
  max: number;
  /** Show the newest ones (the tray) rather than the first in line (the queue). */
  newest?: boolean;
  more: (n: number) => string;
  empty?: ReactNode;
  onOpen: (claimId: string) => void;
}) {
  const shown = newest ? slips.slice(-max) : slips.slice(0, max);
  const hidden = slips.length - shown.length;
  return (
    <div className="grid content-start justify-items-start gap-2">
      {shown.length === 0 ? empty : null}
      {shown.map((s) => (
        <SlipCard key={s.claimId} slip={s} onOpen={onOpen} />
      ))}
      {hidden > 0 ? <p className="font-mono text-xs text-muted-foreground">{more(hidden)}</p> : null}
    </div>
  );
}

function MiniTable({
  p,
  competitors,
  onOpen,
}: {
  p: Pipeline;
  competitors: string[];
  onOpen: (claimId: string) => void;
}) {
  const landed = p.slips.filter((s) => s.place === "cell" && s.claim);
  if (p.rows.length === 0) {
    return <p className="text-xs text-muted-foreground">Checked facts land here.</p>;
  }
  return (
    <div className="-mx-1 overflow-x-auto px-1">
      <table
        className="w-full table-fixed border-separate border-spacing-0 text-xs"
        // On a phone the table scrolls sideways inside its station, never the page.
        style={{ minWidth: `${5.5 + competitors.length * 7.5}rem` }}
      >
        <thead>
          <tr>
            <th scope="col" className="w-[5.5rem] px-1.5 py-1 text-left">
              <span className="sr-only">Fact</span>
            </th>
            {competitors.map((name) => (
              <th
                key={name}
                scope="col"
                className="truncate px-1.5 py-1 text-left font-semibold text-ink-strong"
              >
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {p.rows.map((row) => (
            <tr key={row}>
              <th
                scope="row"
                className="border-t border-border px-1.5 py-1.5 text-left align-top text-[0.6875rem] font-medium text-muted-foreground"
              >
                {ROW_NAMES[row]}
              </th>
              {competitors.map((name) => {
                const inCell = landed
                  .filter((s) => s.row === row && s.competitor === name)
                  .sort((a, b) => a.current.id - b.current.id);
                const shown = inCell.slice(-CELL_MAX);
                return (
                  <td key={name} className="border-t border-border px-1 py-1 align-top">
                    <div className="grid gap-1">
                      {shown.map((s) => (
                        <button
                          key={s.claimId}
                          type="button"
                          data-glide={s.claimId}
                          data-glide-fade=""
                          onClick={() => onOpen(s.claimId)}
                          aria-label={factLabel(s)}
                          className="grid cursor-pointer justify-items-start gap-0.5 rounded-sm bg-card p-1 text-left transition-colors hover:bg-muted"
                        >
                          <span className={cn("w-full truncate font-semibold text-ink-strong", valueLook(s))}>
                            {shownValue(s)}
                          </span>
                          <LabelTag label={s.label} className="text-[0.6875rem] leading-4" />
                        </button>
                      ))}
                      {inCell.length > shown.length ? (
                        <span className="px-1 font-mono text-[0.6875rem] text-muted-foreground">
                          +{inCell.length - shown.length} more
                        </span>
                      ) : null}
                    </div>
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

/* ------------------------------------------------------------------ the stage */

/** The live cards' frame and line animations, put on one beat: each starts when its card goes live, so
 * without this, competitors searched at once pulse out of step. */
const IN_STEP = new Set(["run-orbit", "run-sweep"]);
function useOneBeat() {
  useEffect(() => {
    if (typeof document.getAnimations !== "function") return;
    for (const a of document.getAnimations()) {
      if (a instanceof CSSAnimation && IN_STEP.has(a.animationName) && a.startTime !== 0) a.startTime = 0;
    }
  });
}

function StepCards({ competitors }: { competitors: CompetitorStep[] }) {
  useOneBeat();
  return (
    <ol
      aria-label="Competitors"
      className="grid grid-cols-2 gap-2 sm:grid-cols-[repeat(auto-fit,minmax(11rem,1fr))]"
    >
      {competitors.map((c) => {
        const at = PHASES.indexOf(c.phase);
        return (
          <li
            key={c.name}
            aria-current={c.current ? "step" : undefined}
            className={cn(
              "grid gap-1.5 rounded-lg border bg-card px-3 py-2.5 transition-colors duration-500",
              c.current ? "run-orbit border-brand" : "border-border",
            )}
          >
            <div className="flex items-baseline justify-between gap-2">
              <span className="truncate text-sm font-semibold text-ink-strong">{c.name}</span>
              {c.started ? (
                <span className="shrink-0 font-mono text-[0.6875rem] tabular-nums text-muted-foreground">
                  {c.checked}/{c.found} checked
                </span>
              ) : null}
            </div>
            <div aria-hidden="true" className="flex gap-1">
              {PHASES.map((phase, i) => (
                <i
                  key={phase}
                  className={cn(
                    "h-1 flex-1 rounded-full transition-colors duration-500",
                    c.phase === "done" || (at >= 0 && i < at)
                      ? "bg-ink-strong"
                      : i === at
                        ? cn("bg-brand", c.current && "run-sweep")
                        : "bg-border",
                  )}
                />
              ))}
            </div>
            <Swap text={c.note ?? PHASE_NAME[c.phase]} className="text-xs text-muted-foreground" />
          </li>
        );
      })}
    </ol>
  );
}

function Station({
  title,
  children,
  className,
}: {
  title: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("grid content-start gap-3 rounded-lg border border-border bg-card p-3.5", className)}>
      <h3 className="flex items-center gap-2 text-[0.8125rem] font-semibold text-ink-strong">{title}</h3>
      {children}
    </div>
  );
}

/** The arrows between two stations, with how many facts went each way: down when the stations stack. */
function Arrows({ items }: { items: { back?: boolean; text: string }[] }) {
  return (
    <div className="flex items-center justify-center gap-6 py-1 text-[0.6875rem] xl:flex-col xl:gap-10 xl:py-0">
      {items.map(({ back, text }) => {
        const Icon = back ? ArrowLeft : ArrowRight;
        return (
          <span
            key={text}
            className={cn("flex items-center gap-1 xl:flex-col", back ? "text-ink-strong" : "text-brand-ink")}
          >
            <Icon aria-hidden="true" className="size-4 rotate-90 xl:rotate-0" />
            <span className="whitespace-nowrap font-mono tabular-nums">{text}</span>
          </span>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ the view */

export function RunProgress({
  events,
  steps = [],
  claims,
  competitors = [],
  done = false,
  finishedAt = null,
  paused = false,
  runId = "",
  loadSavedPage,
  onSeeEvidence,
  record,
}: {
  events: ProgressEvent[];
  /** The main agent's steps with no claim; those that name a competitor are the search's (#41). */
  steps?: AgentStepEvent[];
  claims: Claim[];
  /** The confirmed competitors' names, in the order the search reads them. */
  competitors?: string[];
  /** The run has ended: the stage wraps up and gives way to the results banner. */
  done?: boolean;
  /** When the run ended: the summary's duration counts to here, from where the live timer counted. */
  finishedAt?: string | null;
  /** The server is out of reach (#48): the live timer stops. */
  paused?: boolean;
  runId?: string;
  /** Loads a source's saved page; defaults to the API. The design preview passes stub text. */
  loadSavedPage?: (sourceId: number) => Promise<string>;
  /** "See your results" on the results banner: the page shows every fact, then scrolls to the matrix. Without
   * it, the button only scrolls to a matrix already on the page. */
  onSeeEvidence?: () => void;
  /** Page 2 of a finished run: the check as a record, its clock fixed at this time, with no results banner,
   * and the agents' view always open (owner, 2026-12-17). */
  record?: { clock: string; actions?: ReactNode };
}) {
  const finish = useFinishPhase(done);
  const { enter } = finish;
  const phase = record ? "live" : finish.phase;
  const stage = useRef<HTMLElement>(null);
  useEffect(() => {
    if (phase !== "folding" || typeof stage.current?.animate !== "function") return;
    const fold = stage.current.animate(
      [
        { opacity: 1, transform: "none" },
        { opacity: 0, transform: "translateY(-24px)" },
      ],
      { duration: FOLD_MS, easing: "cubic-bezier(0.4, 0, 0.2, 1)", fill: "forwards" },
    );
    return () => fold.cancel();
  }, [phase]);
  const fresh = useFresh(events);
  const p = pipeline({ steps, events, claims, competitors, done, fresh });
  const root = useRef<HTMLDivElement>(null);
  // The slips' glide runs only when a slip moves or the table changes shape.
  useGlide(root, `${p.slips.map((s) => `${s.claimId}:${s.place}`).join()}|${p.rows.join()}`);

  const [openId, setOpenId] = useState<string | null>(null);
  // founder-view: how the agents work is shown, and the founder can fold it away.
  const [inside, setInside] = useState(true);
  const opener = useRef<HTMLElement | null>(null);
  const open = claims.find((c) => c.id === openId);
  const onOpen = (claimId: string) => {
    opener.current = document.activeElement as HTMLElement | null;
    setOpenId(claimId);
  };
  const close = useCallback(() => {
    setOpenId(null);
    opener.current?.focus();
  }, []);
  const load = useCallback(
    (sourceId: number) => (loadSavedPage ? loadSavedPage(sourceId) : getSavedPage(runId, sourceId)),
    [runId, loadSavedPage],
  );

  const names = p.competitors.map((c) => c.name);
  const at = (place: Slip["place"]) => p.slips.filter((s) => s.place === place);
  const desk = at("desk");
  const hop = [...events].reverse().find((e) => e.step === "labelled" && fresh(e.id))?.id ?? null;

  // A screen reader hears the current step in plain words: one line that changes only when the step does.
  const lastClaimEvent = events.at(-1);
  const openStep = steps.filter((s) => s.competitor && s.step === "tool_start").at(-1);
  const said = done
    ? "Run finished."
    : openStep && (!lastClaimEvent || openStep.id > lastClaimEvent.id) && p.main.busy
      ? `Now: ${p.main.text}`
      : SAID_STEP[lastClaimEvent?.step ?? "start"];

  // The same start as the live timer; the end is when the run really ended, a question's wait included.
  const end = finishedAt ?? p.lastAt;
  const took = p.startedAt && end ? (Date.parse(end) - Date.parse(p.startedAt)) / 1000 : 0;
  const seeEvidence = () => {
    if (onSeeEvidence) return onSeeEvidence();
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    document.getElementById("evidence-matrix")?.scrollIntoView({ behavior: still ? "auto" : "smooth" });
  };

  return (
    <section
      ref={stage}
      id={record ? "check-how" : undefined}
      aria-label={record ? "How the check worked" : "Live progress"}
      className="grid scroll-mt-36 gap-4"
    >
      {phase === "done" ? (
        <FinishedBanner took={clock(took)} checked={p.counts.checked} onSee={seeEvidence} enter={enter} />
      ) : (
        <>
          {phase === "live" ? null : <WrapUp />}
          {record ? (
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="grid gap-1">
                <h2 className="flex items-center gap-2.5 text-xl font-semibold tracking-tight text-ink-strong">
                  <SectionNumber id="check-how" />
                  How the check worked
                </h2>
                <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
                  One agent read each pricing page and found facts. A second agent checked every fact against
                  the saved page before it reached your table. Click a fact to see its source.
                </p>
              </div>
              {record.actions}
            </div>
          ) : (
            <div className="grid gap-0.5">
              <h2 className="text-xl font-semibold tracking-tight text-ink-strong">
                Checking your competitors' prices
              </h2>
              <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
                Every fact is checked against the page it came from, then lands in your evidence table. Click
                a fact to see its source.
              </p>
            </div>
          )}

          {record ? null : <FounderSummary p={p} onOpen={onOpen} />}

          {record ? null : (
            <button
              type="button"
              aria-expanded={inside}
              onClick={() => setInside((o) => !o)}
              className="flex cursor-pointer items-center gap-2 justify-self-start rounded-md text-[0.8125rem] font-medium text-ink-strong hover:text-brand-ink"
            >
              <ChevronRight
                aria-hidden="true"
                className={cn("size-4 transition-transform duration-200", inside && "rotate-90")}
              />
              How it works: one agent finds facts, a second checks each one
            </button>
          )}
          {inside || record ? (
            <>
              <div className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-lg border border-border bg-card px-4 py-3 text-[0.8125rem]">
                <div className="flex min-w-[15rem] flex-1 items-center gap-2.5">
                  <AgentAvatar agent="main" busy={p.main.busy} className="size-7" />
                  <span className="min-w-0">
                    <span className="font-semibold text-ink-strong">Main agent</span>{" "}
                    <Swap text={p.main.text} className="text-foreground" shimmer={p.main.busy} />
                  </span>
                </div>
                <div className="flex min-w-[15rem] flex-1 items-center gap-2.5">
                  <AgentAvatar agent="evaluator" busy={p.evaluator.busy} hop={hop} className="size-7" />
                  <span className="min-w-0">
                    <span className="font-semibold text-ink-strong">Evaluator agent</span>{" "}
                    <Swap text={p.evaluator.text} className="text-foreground" shimmer={p.evaluator.busy} />
                  </span>
                </div>
                {record ? (
                  <span
                    role="timer"
                    aria-label="Time taken"
                    className="ml-auto font-mono text-[0.8125rem] tabular-nums text-ink-strong"
                  >
                    {record.clock}
                  </span>
                ) : (
                  <Elapsed since={p.startedAt} paused={paused} />
                )}
              </div>

              {p.competitors.length ? <StepCards competitors={p.competitors} /> : null}

              <div
                ref={root}
                className="grid grid-cols-1 gap-2 xl:grid-cols-[minmax(0,13.5rem)_5.5rem_minmax(0,15rem)_5.5rem_minmax(0,1fr)] xl:gap-0"
              >
                <Station
                  title={
                    <>
                      <AgentAvatar agent="main" busy={p.main.busy} />
                      1. Finds facts
                    </>
                  }
                >
                  <Stack
                    slips={at("tray")}
                    max={TRAY_MAX}
                    newest
                    more={(n) => `+${n} more found`}
                    empty={
                      <Swap
                        text={p.slips.length ? "Looking for the next fact" : "No facts yet"}
                        className="text-xs text-muted-foreground"
                      />
                    }
                    onOpen={onOpen}
                  />
                </Station>
                <Arrows
                  items={[
                    { text: `handed ${p.counts.handed}` },
                    { back: true, text: `sent back ${p.counts.sentBack}` },
                  ]}
                />
                <Station
                  title={
                    <>
                      <AgentAvatar agent="evaluator" busy={p.evaluator.busy} hop={hop} />
                      2. Checks each one
                    </>
                  }
                >
                  <div className="grid min-h-28 place-items-center rounded-lg border-[1.5px] border-dashed border-line-strong p-2">
                    <Stack
                      slips={desk}
                      max={DESK_MAX}
                      more={(n) => `+${n} more being checked`}
                      empty={
                        <Swap
                          text={
                            at("queue").length ? "Waiting for an evaluator agent" : "Nothing to check yet"
                          }
                          className="text-xs text-muted-foreground"
                        />
                      }
                      onOpen={onOpen}
                    />
                  </div>
                  <div className="grid gap-2">
                    <p className="text-xs text-muted-foreground">Waiting in line</p>
                    <Stack
                      slips={at("queue")}
                      max={QUEUE_MAX}
                      more={(n) => `+${n} more waiting`}
                      onOpen={onOpen}
                    />
                  </div>
                </Station>
                <Arrows items={[{ text: `landed ${p.counts.landed}` }]} />
                <Station
                  title={
                    <>
                      <Table2 aria-hidden="true" className="size-5" strokeWidth={1.8} />
                      3. Your evidence table
                    </>
                  }
                >
                  <MiniTable p={p} competitors={names} onOpen={onOpen} />
                </Station>
              </div>
            </>
          ) : null}
        </>
      )}
      <output className="sr-only">{said}</output>
      {open ? <CitationPanel claim={open} loadSavedPage={load} onClose={close} /> : null}
    </section>
  );
}

const STATUS: Record<Slip["place"], string> = {
  tray: "Found",
  queue: "Waiting to be checked",
  desk: "Being checked",
  cell: "Checked",
};

/** How far the search is, in a founder's terms: competitors done, a share for one under way. */
function share(competitors: CompetitorStep[]): number {
  if (!competitors.length) return 0;
  const each = competitors.map((c) =>
    c.phase === "done" || c.phase === "skipped"
      ? 1
      : c.started
        ? 0.15 + 0.7 * (c.found ? c.checked / c.found : 0)
        : 0,
  );
  return each.reduce((a, b) => a + b, 0) / competitors.length;
}

/**
 * founder-view (owner's request 2026-12-16): what a founder wants while the run goes on, first: how far it is,
 * and the prices found so far as a table that fills in, each with where its check stands.
 */
function FounderSummary({ p, onOpen }: { p: Pipeline; onOpen: (claimId: string) => void }) {
  const done = p.competitors.filter((c) => c.phase === "done" || c.phase === "skipped").length;
  const prices = p.slips.filter((s) => s.claim?.kind === "price");
  const pct = Math.round(share(p.competitors) * 100);
  return (
    <div className="grid gap-4">
      <div className="grid gap-2 rounded-lg border border-border bg-card px-4 py-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2 text-[0.8125rem]">
          <span className="font-semibold text-ink-strong">
            {done} of {p.competitors.length} competitors done · {p.counts.checked}{" "}
            {p.counts.checked === 1 ? "fact" : "facts"} checked
          </span>
          <span className="text-xs text-muted-foreground">You can leave this page; the run goes on.</span>
        </div>
        <div
          role="progressbar"
          aria-label="Competitors done"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
          className="h-2 overflow-hidden rounded-full bg-muted"
        >
          <div
            className="h-full rounded-full bg-brand transition-[width] duration-700"
            style={{ width: `${Math.max(pct, 3)}%` }}
          />
        </div>
      </div>
      <div className="grid gap-2">
        <h3 className="text-[0.9375rem] font-semibold text-ink-strong">Prices found so far</h3>
        {prices.length ? (
          <div className="overflow-x-auto rounded-lg border border-border bg-card">
            <table
              aria-label="Prices found so far"
              className="w-full min-w-[32rem] border-collapse text-left text-[0.8125rem]"
            >
              <thead>
                <tr className="bg-muted text-xs text-muted-foreground">
                  <th className="px-3 py-2 font-medium">Competitor</th>
                  <th className="px-3 py-2 font-medium">Plan</th>
                  <th className="px-3 py-2 font-medium">Price</th>
                  <th className="px-3 py-2 font-medium">Check</th>
                </tr>
              </thead>
              <tbody>
                {prices.map((s) => (
                  <tr key={s.claimId} className="border-t border-border animate-drop-in">
                    <td className="px-3 py-2">{s.competitor}</td>
                    <td className="px-3 py-2 text-muted-foreground">{s.claim?.plan || "–"}</td>
                    <td className="px-3 py-2">
                      <button
                        type="button"
                        onClick={() => onOpen(s.claimId)}
                        className="cursor-pointer text-left font-semibold text-ink-strong underline decoration-line-strong underline-offset-2 hover:text-brand-ink"
                      >
                        {s.claim?.value_text}
                      </button>
                    </td>
                    <td className="px-3 py-2">
                      {s.place === "cell" && s.claim?.label ? (
                        <LabelTag label={s.claim.label} dismissed={s.claim.founder_dismissed} />
                      ) : (
                        <span
                          className={cn(
                            "text-xs",
                            s.place === "desk" ? "text-brand-ink" : "text-muted-foreground",
                          )}
                        >
                          {STATUS[s.place]}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-xs text-muted-foreground">
            The first prices appear here as soon as they are found.
          </p>
        )}
      </div>
    </div>
  );
}

type FinishPhase = "live" | "wrapping" | "folding" | "done";

/** live → wrapping (the last facts land while a bar fills) → folding (the stage slides away) → done. A run
 * already finished when the page opens starts at done, and so does one that ends under prefers-reduced-motion:
 * then nothing moves. `enter`: the banner slides in, as the run ended while the page was open. */
function useFinishPhase(done: boolean): { phase: FinishPhase; enter: boolean } {
  const [phase, setPhase] = useState<FinishPhase>(done ? "done" : "live");
  const [enter, setEnter] = useState(false);
  const was = useRef(done);
  useEffect(() => {
    if (done === was.current) return;
    was.current = done;
    if (!done) {
      setPhase("live");
      setEnter(false);
      return;
    }
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setPhase("done");
      return;
    }
    setEnter(true);
    setPhase("wrapping");
    const fold = setTimeout(() => setPhase("folding"), WRAP_MS);
    const end = setTimeout(() => setPhase("done"), WRAP_MS + FOLD_MS);
    return () => {
      clearTimeout(fold);
      clearTimeout(end);
    };
  }, [done]);
  return { phase, enter };
}

/** The buffer between the last fact and the results: a bar that fills while the run wraps up. The bar starts
 * at an inline scaleX(0): Tailwind v4's `scale-x-0` sets the `scale` property, which would hold the bar at 0
 * whatever the animation's `transform` does. */
function WrapUp() {
  const bar = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (typeof bar.current?.animate !== "function") return;
    const fill = bar.current.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], {
      duration: WRAP_MS,
      easing: "cubic-bezier(0.3, 0, 0.2, 1)",
      fill: "forwards",
    });
    return () => fill.cancel();
  }, []);
  return (
    <output className="grid gap-2 rounded-lg border border-border bg-card px-4 py-3">
      <span className="flex items-center gap-2 text-sm font-medium text-ink-strong">
        <span aria-hidden="true" className="size-2 rounded-full bg-brand motion-safe:animate-pulse" />
        Wrapping up your results…
      </span>
      <span aria-hidden="true" className="h-1.5 overflow-hidden rounded-full bg-border">
        <span
          ref={bar}
          className="block h-full origin-left rounded-full bg-brand"
          style={{ transform: "scaleX(0)" }}
        />
      </span>
    </output>
  );
}

/** "Your results are ready": the finished run's one line, with the way to the results. */
function FinishedBanner({
  took,
  checked,
  onSee,
  enter,
}: {
  took: string;
  checked: number;
  onSee: () => void;
  /** Slide in from above: the run ended while the page was open. */
  enter: boolean;
}) {
  const box = useRef<HTMLOutputElement>(null);
  useEffect(() => {
    if (!enter || typeof box.current?.animate !== "function") return;
    const slide = box.current.animate(
      [
        { opacity: 0, transform: "translateY(-20px)" },
        { opacity: 1, transform: "translateY(2px)", offset: 0.75 },
        { opacity: 1, transform: "none" },
      ],
      { duration: ENTER_MS, easing: "cubic-bezier(0.2, 0, 0, 1)" },
    );
    return () => slide.cancel();
  }, [enter]);
  return (
    <output
      ref={box}
      className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border-2 border-brand bg-brand-soft px-4 py-4"
    >
      <CircleCheck aria-hidden="true" className="size-6 text-brand" />
      <span className="grid">
        <span className="text-base font-semibold text-ink-strong">Your results are ready</span>
        <span className="text-[0.8125rem] text-foreground">
          {checked} {checked === 1 ? "fact" : "facts"} checked in {took}
        </span>
      </span>
      <Button type="button" size="sm" className="ml-auto" onClick={onSee}>
        <ArrowDown aria-hidden="true" />
        See your results
      </Button>
    </output>
  );
}
