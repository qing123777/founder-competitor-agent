// Screen 2: the real ProposalSteps fed by a scripted proposal on a clock (calls 2+3 and 5+6 run together, as
// the real agent's do), then the proposal itself with the steps folded above it. Replay starts it again.
import { RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import type { AgentStepEvent } from "@/api";
import { CompetitorProposal } from "@/CompetitorProposal";
import { Button } from "@/components/ui/button";
import { ProposalSteps } from "@/ProposalSteps";
import { stubApiProposal } from "./previewData";

const CALLS: { caption: string; start: number; end: number }[] = [
  { caption: "Searching the company directory: AI support agent for SaaS", start: 6, end: 7.5 },
  { caption: "Searching the company directory: support AI priced per conversation", start: 6.2, end: 8 },
  { caption: "Searching the web: AI support agent pricing per conversation", start: 12, end: 15 },
  { caption: "Searching the web: AI helpdesk for small SaaS teams pricing", start: 12.3, end: 16 },
];
const READY = 22;
const PROPOSAL = stubApiProposal();

function stepsAt(t: number, start: number): AgentStepEvent[] {
  const events = CALLS.flatMap((c, i) => [
    { call: i + 1, step: "tool_start" as const, t: c.start, caption: c.caption },
    { call: i + 1, step: "tool_done" as const, t: c.end, caption: c.caption },
  ]).sort((a, b) => a.t - b.t);
  return events
    .filter((e) => e.t <= t)
    .map((e, i) => ({
      id: i + 1,
      claim_id: null,
      tool_call: e.call,
      step: e.step,
      agent: "main",
      caption: e.caption,
      label: null,
      at: new Date(start + e.t * 1000).toISOString(),
    }));
}

export function ProposalPhase({ onConfirm }: { onConfirm: () => void }) {
  const [start, setStart] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());
  const t = (now - start) / 1000;
  const ready = t >= READY;
  useEffect(() => {
    if (ready) return;
    const id = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(id);
  }, [ready]);
  const startedAt = new Date(start).toISOString();
  return (
    <div className="grid gap-8">
      <div className="flex justify-end">
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setStart(Date.now());
            setNow(Date.now());
          }}
        >
          <RotateCcw aria-hidden="true" /> Replay
        </Button>
      </div>
      <ProposalSteps
        key={start}
        steps={stepsAt(t, start)}
        startedAt={startedAt}
        readyAt={ready ? new Date(start + READY * 1000).toISOString() : null}
        competitors={PROPOSAL.competitors.length}
      />
      {ready ? (
        <CompetitorProposal proposal={PROPOSAL} onConfirm={onConfirm} onSearchExpand={async () => PROPOSAL} />
      ) : null}
    </div>
  );
}
