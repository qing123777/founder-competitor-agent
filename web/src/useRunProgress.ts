import { useEffect, useState } from "react";
import { type AgentStepEvent, type Label, type ProgressEvent, progressUrl } from "./api";

/** How the stream ends: the run ended, or the proposal is ready for the founder. */
export type RunEnd = "done" | "failed" | "awaiting_confirmation";

export interface RunProgressState {
  /** Every claim's progress event so far, oldest first. On a reload the stream replays them from Postgres. */
  events: ProgressEvent[];
  /** The main agent's steps while it proposes competitors, oldest first (also replayed on a reload). */
  steps: AgentStepEvent[];
  /** How the run ended, once the stream says so; null while it runs. */
  ended: RunEnd | null;
}

/** The live progress of a run, over SSE (native EventSource; it reconnects by itself and resumes after the
 * last event id). The stream closes once the run has ended, or the proposal is ready. What it delivered stays
 * until `runId` or `stage` changes: a new stage (the price search after the proposal) opens a new stream. */
export function useRunProgress(runId: string | null, stage = ""): RunProgressState {
  const [state, setState] = useState<RunProgressState>({ events: [], steps: [], ended: null });

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new `stage` opens a new stream.
  useEffect(() => {
    setState({ events: [], steps: [], ended: null });
    if (!runId) return;
    const source = new EventSource(progressUrl(runId));
    source.addEventListener("progress", (e) => {
      const event: ProgressEvent | AgentStepEvent = JSON.parse((e as MessageEvent).data);
      setState((s) => {
        if (event.claim_id === null) {
          return s.steps.some((x) => x.id === event.id) ? s : { ...s, steps: [...s.steps, event] };
        }
        return s.events.some((x) => x.id === event.id) ? s : { ...s, events: [...s.events, event] };
      });
    });
    source.addEventListener("end", (e) => {
      const { status } = JSON.parse((e as MessageEvent).data) as { status: RunEnd };
      source.close(); // or EventSource would reconnect
      setState((s) => ({ ...s, ended: status }));
    });
    return () => source.close();
  }, [runId, stage]);

  return state;
}

/** One claim in the progress view: its steps so far and where it is now. */
export interface ClaimProgress {
  claimId: string;
  events: ProgressEvent[];
  current: ProgressEvent;
  /** The agent holding the claim now; null once it is labelled. */
  agent: ProgressEvent["agent"];
  /** The last move between the agents: handed over (→) or sent back (←). */
  arrow: "handed" | "sentback" | null;
  label: Label | null;
}

/** Group events by claim, in the order claims first appear. */
export function claimProgress(events: ProgressEvent[]): ClaimProgress[] {
  const byClaim = new Map<string, ProgressEvent[]>();
  for (const e of events) byClaim.set(e.claim_id, [...(byClaim.get(e.claim_id) ?? []), e]);
  return [...byClaim].map(([claimId, steps]) => {
    const current = steps[steps.length - 1];
    const move = [...steps].reverse().find((e) => e.step === "handed" || e.step === "sentback");
    const labelled = [...steps].reverse().find((e) => e.step === "labelled");
    return {
      claimId,
      events: steps,
      current,
      agent: current.agent,
      arrow: move ? (move.step as "handed" | "sentback") : null,
      label: labelled?.label ?? null,
    };
  });
}
