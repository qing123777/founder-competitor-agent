// Screen 3 (#13): the real RunProgress and EvidenceMatrix, fed by a scripted fake run on a clock, with pause
// and replay for the preview.
import { Pause, Play, RotateCcw } from "lucide-react";
import type { Claim, ProgressEvent, ProgressStep } from "@/api";
import { Button } from "@/components/ui/button";
import { EvidenceMatrix } from "@/EvidenceMatrix";
import { RunProgress } from "@/RunProgress";
import { loadStubPage, MATRIX_CLAIMS } from "./previewData";
import { CLAIMS, clock, useRunClock } from "./progressScript";
import { PrototypeSwitcher, QuestionCard, variantFromUrl } from "./QuestionPlacementPrototype";

const AGENT: Record<ProgressStep, ProgressEvent["agent"]> = {
  found: "main",
  handed: "evaluator",
  checking: "evaluator",
  sentback: "main",
  labelled: null,
};

/** The script's events up to time t, in the API's shape. "Searching again" is not a real step: dropped. */
function eventsAt(t: number): ProgressEvent[] {
  return CLAIMS.flatMap((c) =>
    c.events.filter((e) => e.t <= t && e.step !== "searching").map((e) => ({ e, c })),
  )
    .sort((a, b) => a.e.t - b.e.t)
    .map(({ e, c }, i) => {
      const step = e.step as ProgressStep;
      return {
        id: i + 1,
        claim_id: c.id,
        step,
        agent: AGENT[step],
        caption: e.caption,
        label: step === "labelled" ? c.label : null,
        at: "2026-11-23T10:00:00Z",
      };
    });
}

function claimsAt(t: number): Claim[] {
  const source = MATRIX_CLAIMS[0].source;
  return CLAIMS.map((c) => {
    const labelled = c.events.some((e) => e.t <= t && e.step === "labelled");
    return {
      id: c.id,
      company: c.company,
      plan: c.plan,
      kind: c.kind,
      value_text: c.value,
      quote: c.quote,
      label: labelled ? c.label : null,
      reason: labelled ? c.reason : null,
      citation: c.citation,
      support_check: null,
      source,
    };
  });
}

export function LiveProgress() {
  const c = useRunClock();
  const variant = variantFromUrl();
  const events = eventsAt(c.t);
  const claims = claimsAt(c.t);
  const labelled = claims.filter((x) => x.label !== null);

  return (
    <div className="grid gap-8">
      <div className="flex items-center justify-end gap-1">
        <span className="mr-2 font-mono text-xs tabular-nums text-muted-foreground">{clock(c.t)}</span>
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
      {variant === "A" ? <QuestionCard /> : null}
      <RunProgress events={events} claims={claims} done={c.done} />
      {variant === "B" ? <QuestionCard /> : null}
      {variant ? <PrototypeSwitcher current={variant} /> : null}
      {labelled.length ? (
        <section aria-label="Evidence matrix" className="grid gap-3">
          <h2 className="text-base font-semibold text-ink-strong">Evidence matrix</h2>
          <EvidenceMatrix runId="preview" claims={labelled} loadSavedPage={loadStubPage} />
        </section>
      ) : null}
    </div>
  );
}
