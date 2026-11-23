// The live progress view (ticket #13): one row per claim, showing which agent holds it, the last move
// between the agents (→ handed over, ← sent back), its latest caption and its final label. Plain on purpose:
// the "two agents" visual comes with the UI redesign, which restyles this component.
import { useState } from "react";
import type { Claim, ProgressEvent } from "./api";
import { type ClaimProgress, claimProgress } from "./useRunProgress";

const AGENT_NAME = { main: "Main agent", evaluator: "Evaluator agent" } as const;

const ARROW = {
  handed: { symbol: "→", text: "Handed to the evaluator agent" },
  sentback: { symbol: "←", text: "Sent back to the main agent" },
} as const;

export function RunProgress({ events, claims }: { events: ProgressEvent[]; claims: Claim[] }) {
  const [open, setOpen] = useState<string | null>(null);
  const rows = claimProgress(events);
  return (
    <section aria-label="Live progress" className="progress">
      <h2>Live progress</h2>
      <p className="progress-lanes">
        <span>Main agent</span>
        <span>Evaluator agent</span>
      </p>
      {rows.length === 0 ? <p>Waiting for the main agent's first claim…</p> : null}
      <ul className="progress-claims">
        {rows.map((row) => (
          <ProgressRow
            key={row.claimId}
            row={row}
            claim={claims.find((c) => c.id === row.claimId)}
            open={open === row.claimId}
            onToggle={() => setOpen(open === row.claimId ? null : row.claimId)}
          />
        ))}
      </ul>
    </section>
  );
}

function ProgressRow({
  row,
  claim,
  open,
  onToggle,
}: {
  row: ClaimProgress;
  claim: Claim | undefined;
  open: boolean;
  onToggle: () => void;
}) {
  const arrow = row.agent && row.arrow ? ARROW[row.arrow] : null;
  return (
    <li data-agent={row.agent ?? "done"} data-step={row.current.step}>
      <button type="button" aria-expanded={open} onClick={onToggle}>
        <span className="progress-agent">{row.agent ? AGENT_NAME[row.agent] : "Done"}</span>
        {arrow ? (
          <span className="progress-arrow" role="img" aria-label={arrow.text}>
            {arrow.symbol}
          </span>
        ) : null}
        <span className="progress-caption">{row.current.caption}</span>
        {row.label ? <span className={`label label-${row.label}`}>{row.label}</span> : null}
      </button>
      {open ? (
        <section aria-label={`Details of ${row.claimId}`} className="progress-details">
          {claim ? (
            <p>
              {claim.company} {claim.plan}: {claim.value_text}
              {claim.quote ? <q>{claim.quote}</q> : null}
            </p>
          ) : null}
          <ol>
            {row.events.map((e) => (
              <li key={e.id}>
                {e.step === "handed" || e.step === "sentback" ? `${ARROW[e.step].symbol} ` : ""}
                {e.caption}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
    </li>
  );
}
