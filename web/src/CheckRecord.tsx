// Page 2 of a finished run (owner, 2026-12-17): how the check went, as a record of the run's own progress
// events, with a replay of them at speed, and every fact it checked with its label.
import { Play, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { LabelTag } from "@/components/LabelTag";
import { SectionNumber } from "@/components/SectionBar";
import { Button } from "@/components/ui/button";
import { type AgentStepEvent, type Claim, getSavedPage, type ProgressEvent } from "./api";
import { CitationPanel } from "./CitationPanel";
import { searchStartedAt } from "./pipeline";
import { clock, RunProgress } from "./RunProgress";
import { ROW_NAMES, ROW_ORDER, rowOf } from "./rows";

/** How long a replay of the whole check takes, whatever the run's own length. */
export const REPLAY_MS = 12000;

const ms = (iso: string) => Date.parse(iso);

export function CheckRecord({
  runId,
  events,
  steps,
  claims,
  competitors,
  finishedAt,
  loadSavedPage,
}: {
  runId: string;
  events: ProgressEvent[];
  steps: AgentStepEvent[];
  claims: Claim[];
  competitors: string[];
  finishedAt: string | null;
  loadSavedPage?: (sourceId: number) => Promise<string>;
}) {
  const start = searchStartedAt(steps, events);
  const end = finishedAt ?? events.at(-1)?.at ?? null;
  const took = start && end ? clock((ms(end) - ms(start)) / 1000) : "";

  // The replay walks the run's events and search steps in their order, at the run's own pace sped up to fit
  // REPLAY_MS; `cut` is the id of the last one shown, null when the record shows the whole check.
  const timeline = useMemo(
    () => [...events, ...steps.filter((s) => s.competitor)].sort((a, b) => a.id - b.id),
    [events, steps],
  );
  const [cut, setCut] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>();
  useEffect(() => () => clearTimeout(timer.current), []);
  const replay = () => {
    clearTimeout(timer.current);
    if (!timeline.length) return;
    const t0 = ms(timeline[0].at);
    const span = Math.max(1, ms(timeline.at(-1)?.at ?? timeline[0].at) - t0);
    const begin = performance.now();
    let i = 0;
    const next = () => {
      const now = performance.now() - begin;
      while (i < timeline.length && ((ms(timeline[i].at) - t0) / span) * REPLAY_MS <= now) i++;
      if (i >= timeline.length) {
        setCut(null);
        return;
      }
      setCut(i ? timeline[i - 1].id : -1);
      timer.current = setTimeout(next, 60);
    };
    setCut(-1);
    timer.current = setTimeout(next, 60);
  };
  const replaying = cut !== null;
  const shownEvents = replaying ? events.filter((e) => e.id <= cut) : events;
  const shownSteps = replaying ? steps.filter((s) => s.id <= cut) : steps;
  // A claim shows its label only once the replay reaches its labelled event.
  const labelled = new Set(shownEvents.filter((e) => e.step === "labelled").map((e) => e.claim_id));
  const shownClaims = replaying
    ? claims.map((c) => (labelled.has(c.id) ? c : { ...c, label: null }))
    : claims;
  const lastAt = replaying ? timeline.find((x) => x.id === cut)?.at : undefined;
  const shownClock = replaying ? clock(start && lastAt ? (ms(lastAt) - ms(start)) / 1000 : 0) : took;

  return (
    <div className="grid gap-12">
      <RunProgress
        events={shownEvents}
        steps={shownSteps}
        claims={shownClaims}
        competitors={competitors}
        done={!replaying}
        finishedAt={finishedAt}
        runId={runId}
        loadSavedPage={loadSavedPage}
        record={{
          clock: shownClock,
          actions: timeline.length ? (
            <Button type="button" variant="outline" onClick={replay} disabled={replaying}>
              {replaying ? (
                <RotateCcw aria-hidden="true" className="animate-spin" />
              ) : (
                <Play aria-hidden="true" />
              )}
              {replaying ? "Replaying…" : "Replay the check"}
            </Button>
          ) : null,
        }}
      />
      <CheckedFacts runId={runId} claims={claims} loadSavedPage={loadSavedPage} />
    </div>
  );
}

/** Every fact the run checked, with its label, by competitor and by row; a number opens its source. */
function CheckedFacts({
  runId,
  claims,
  loadSavedPage,
}: {
  runId: string;
  claims: Claim[];
  loadSavedPage?: (sourceId: number) => Promise<string>;
}) {
  const [open, setOpen] = useState<Claim | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const close = useCallback(() => {
    setOpen(null);
    opener.current?.focus();
  }, []);
  const load = useCallback(
    (sourceId: number) => (loadSavedPage ? loadSavedPage(sourceId) : getSavedPage(runId, sourceId)),
    [runId, loadSavedPage],
  );
  const facts = [...claims].sort(
    (a, b) =>
      a.company.localeCompare(b.company) ||
      ROW_ORDER.indexOf(rowOf(a)) - ROW_ORDER.indexOf(rowOf(b)) ||
      a.citation - b.citation,
  );
  return (
    <section id="check-facts" aria-label="What was checked" className="grid scroll-mt-36 gap-3">
      <div className="grid gap-1">
        <h2 className="flex items-center gap-2.5 text-xl font-semibold tracking-tight text-ink-strong">
          <SectionNumber id="check-facts" />
          What was checked
        </h2>
        <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
          {facts.length} facts. A fact the evaluator agent could not match to its page keeps its label, so you
          can see it.
        </p>
      </div>
      {facts.length ? (
        <div className="overflow-x-auto rounded-lg border border-border bg-card">
          <table className="w-full text-[0.8125rem]">
            <thead className="bg-muted text-left text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5 font-medium">Competitor</th>
                <th className="px-4 py-2.5 font-medium">Fact</th>
                <th className="px-4 py-2.5 font-medium">Check</th>
                <th className="px-4 py-2.5 font-medium">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {facts.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-2 align-top font-medium text-ink-strong">{c.company}</td>
                  <td className="px-4 py-2 align-top">
                    <span className="text-xs text-muted-foreground">
                      {ROW_NAMES[rowOf(c)]}
                      {c.plan ? ` · ${c.plan}` : ""}
                    </span>
                    <span className="block text-foreground">{c.value_text}</span>
                  </td>
                  <td className="px-4 py-2 align-top">
                    <LabelTag label={c.label} dismissed={c.founder_dismissed} />
                  </td>
                  <td className="px-4 py-2 align-top">
                    <button
                      type="button"
                      aria-label={`Citation ${c.citation}`}
                      onClick={(e) => {
                        opener.current = e.currentTarget;
                        setOpen(c);
                      }}
                      className="cursor-pointer font-mono text-xs text-muted-foreground underline decoration-line-strong underline-offset-2 hover:text-foreground"
                    >
                      {c.citation}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {open ? <CitationPanel claim={open} loadSavedPage={load} onClose={close} /> : null}
    </section>
  );
}
