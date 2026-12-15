// Screen 3 (#13, #41): the real RunProgress and EvidenceMatrix, fed by a scripted fake run on a clock, with
// pause and replay for the preview, and a stub direction question above the stage until it is answered.
import { Pause, Play, RotateCcw } from "lucide-react";
import { useState } from "react";
import type { AgentStepEvent, Claim, PendingQuestion, ProgressEvent, ProgressStep } from "@/api";
import { Button } from "@/components/ui/button";
import { DirectionQuestion } from "@/DirectionQuestion";
import { EvidenceSection } from "@/EvidenceMatrix";
import { RunProgress } from "@/RunProgress";
import { RunUsage } from "@/RunUsage";
import { loadStubPage, MATRIX_CLAIMS, usageAt } from "./previewData";
import { CLAIMS, COMPETITORS, clock, SCRIPT, useRunClock } from "./progressScript";

const AGENT: Record<ProgressStep, ProgressEvent["agent"]> = {
  found: "main",
  handed: "evaluator",
  checking: "evaluator",
  sentback: "main",
  labelled: null,
};

const QUESTION: PendingQuestion = {
  id: 1,
  question: "Tidio also sells a separate AI agent plan, Lyro. Should the search include it?",
  options: ["Include Lyro", "Only the main plans"],
  asked_by: "main agent",
};

/** The script's events up to time t, in the API's shape: the main agent's steps and the facts' steps. */
export function eventsAt(t: number, startedAt: number) {
  const steps: AgentStepEvent[] = [];
  const events: ProgressEvent[] = [];
  SCRIPT.forEach((e, i) => {
    if (e.t > t) return;
    const at = new Date(startedAt + e.t * 1000).toISOString();
    if (e.kind === "step") {
      steps.push({
        id: i + 1,
        claim_id: null,
        tool_call: e.step === "competitor_done" ? null : e.call,
        step: e.step,
        agent: "main",
        caption: e.caption,
        label: null,
        competitor: e.competitor,
        at,
      });
    } else {
      const label = e.step === "labelled" ? e.claim.label : null;
      events.push({
        id: i + 1,
        claim_id: e.claim.id,
        step: e.step,
        agent: AGENT[e.step],
        caption: label ? e.caption[0].toUpperCase() + e.caption.slice(1) : e.caption,
        label,
        competitor: e.claim.company,
        at,
      });
    }
  });
  return { steps, events };
}

/** The claims found by time t, labelled once their label is stamped. */
export function claimsAt(t: number): Claim[] {
  return CLAIMS.flatMap((c) => {
    const past = SCRIPT.filter((e) => e.kind === "claim" && e.claim === c && e.t <= t);
    if (past.length === 0) return [];
    const labelled = past.some((e) => e.kind === "claim" && e.step === "labelled");
    const source = (MATRIX_CLAIMS.find((m) => m.id === c.id) ?? MATRIX_CLAIMS[0]).source;
    return [
      {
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
      },
    ];
  });
}

export function LiveProgress() {
  const c = useRunClock();
  const { steps, events } = eventsAt(c.t, c.startedAt);
  const claims = claimsAt(c.t);
  const labelled = claims.filter((x) => x.label !== null);
  // Answered for this play of the script; a replay asks again.
  const [answered, setAnswered] = useState<number | null>(null);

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
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => {
            // PROTOTYPE: variant B asks for the browser notification on a click.
            if ("Notification" in window && Notification.permission === "default")
              void Notification.requestPermission();
            c.replay();
          }}
        >
          <RotateCcw aria-hidden="true" />
          Replay
        </Button>
      </div>
      {!c.done && answered !== c.startedAt ? (
        <DirectionQuestion question={QUESTION} onAnswer={async () => setAnswered(c.startedAt)} />
      ) : null}
      <RunProgress
        // A replay starts a fresh view, so its slips move and stamp again.
        key={c.startedAt}
        events={events}
        steps={steps}
        claims={claims}
        competitors={COMPETITORS.map((x) => x.name)}
        done={c.done}
        loadSavedPage={loadStubPage}
      />
      <RunUsage
        usage={usageAt(events.length + steps.length)}
        since={new Date(c.startedAt).toISOString()}
        until={c.done ? new Date(c.startedAt + c.t * 1000).toISOString() : null}
      />
      {labelled.length ? (
        <EvidenceSection runId="preview" claims={labelled} loadSavedPage={loadStubPage} />
      ) : null}
    </div>
  );
}
