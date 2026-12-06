// The two agents' faces on the run page (#41, the "Face" set picked by the owner on 2026-12-06): white with
// an ink outline. The main agent has two dot eyes and a smile; the evaluator agent round glasses with pupils
// and a flat mouth. Both blink every few seconds. While busy they wear a cobalt ring, the main agent's eyes
// look left and right as it reads, and the evaluator agent's peer; the evaluator agent hops when it stamps a
// label. All of it stops under prefers-reduced-motion (styles.css).
import { cn } from "@/lib/utils";

export type AgentRole = "main" | "evaluator";

const NAME: Record<AgentRole, string> = { main: "Main agent", evaluator: "Evaluator agent" };

export function AgentAvatar({
  agent,
  busy = false,
  hop,
  className,
}: {
  agent: AgentRole;
  busy?: boolean;
  /** Changes each time the evaluator agent stamps a label: the avatar hops once. */
  hop?: string | number | null;
  /** Its size, such as `size-8`. */
  className?: string;
}) {
  return (
    <span
      // A new hop key replays the hop.
      key={hop ?? "still"}
      data-agent={agent}
      data-busy={busy || undefined}
      aria-hidden="true"
      className={cn(
        "agent-avatar relative inline-grid size-8 shrink-0 place-items-center rounded-full border-[1.5px] border-ink-strong bg-card text-ink-strong transition-shadow duration-200",
        busy && "ring-2 ring-brand ring-offset-2 ring-offset-background",
        hop != null && "animate-agent-hop",
        className,
      )}
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={agent === "main" ? 1.6 : 1.5}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="size-[96%]"
      >
        <title>{NAME[agent]}</title>
        {agent === "main" ? (
          <>
            <g className="agent-eyes">
              <circle className="agent-eye" cx="9" cy="10.5" r="1.25" fill="currentColor" stroke="none" />
              <circle className="agent-eye" cx="15" cy="10.5" r="1.25" fill="currentColor" stroke="none" />
            </g>
            <path d="M9 14.5c1.6 1.4 4.4 1.4 6 0" />
          </>
        ) : (
          <>
            <circle cx="8.5" cy="10.5" r="2.5" />
            <circle cx="15.5" cy="10.5" r="2.5" />
            <path d="M11 10.5h2" />
            <g className="agent-eyes">
              <circle className="agent-eye" cx="8.5" cy="10.5" r="1" fill="currentColor" stroke="none" />
              <circle className="agent-eye" cx="15.5" cy="10.5" r="1" fill="currentColor" stroke="none" />
            </g>
            <path d="M10 15.5h4" />
          </>
        )}
      </svg>
    </span>
  );
}
