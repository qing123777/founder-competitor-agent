// What one run used (#43), under the run's progress: a card folded to one line of totals that opens to three
// small tables (models, tools, outside services). While the run goes on, the page reads the run again every
// second, so the numbers move with it.
import { ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";
import { isAfter } from "@/prototype/variant";
import type { RunUsage as Usage } from "./api";

/** "private/nvidia/nemotron-3.5" → "nemotron-3.5": the model, without the provider's path. */
const modelName = (name: string) => name.split("/").pop() || name;

const number = new Intl.NumberFormat("en-US");

/** A count written short for the one-line summary: 999, 1.5k, 12k, 1.3M. */
export function shortCount(n: number): string {
  if (n < 1_000) return String(n);
  if (n < 10_000) return `${Number((n / 1_000).toFixed(1))}k`;
  if (n < 1_000_000) return `${Math.round(n / 1_000)}k`;
  return `${Number((n / 1_000_000).toFixed(1))}M`;
}

const clock = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

const plural = (n: number, one: string, many: string) => `${shortCount(n)} ${n === 1 ? one : many}`;

const SERVICES: { key: keyof Usage["services"]; name: string }[] = [
  { key: "searches", name: "Searches" },
  { key: "pages", name: "Pages fetched" },
  { key: "scrapfly", name: "Through Scrapfly" },
  { key: "wayback", name: "Wayback copies" },
  { key: "nli", name: "NLI checks" },
  { key: "rates", name: "Exchange-rate calls" },
];

const num = "py-1 pl-3 text-right font-mono tabular-nums text-ink-strong";
const head = "pb-1 text-left text-xs font-medium text-muted-foreground";

function Table({
  name,
  columns,
  rows,
  words = false,
}: {
  name: string;
  columns: string[];
  rows: (string | number)[][];
  /** The first column is plain words, not names from the code. */
  words?: boolean;
}) {
  return (
    <div className="grid min-w-0 content-start gap-1.5">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{name}</h3>
      {rows.length === 0 ? (
        <p className="text-[0.8125rem] text-muted-foreground">None yet</p>
      ) : (
        <div className="overflow-x-auto">
          <table aria-label={name} className="w-full border-collapse text-[0.8125rem]">
            <thead>
              <tr className="border-b border-border">
                {columns.map((c, i) => (
                  <th key={c} scope="col" className={i === 0 ? head : `${head} pl-3 text-right`}>
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(([label, ...counts]) => (
                <tr key={label} className="border-b border-border last:border-0">
                  <td
                    className={
                      words ? "py-1 text-foreground" : "break-all py-1 font-mono text-xs text-foreground"
                    }
                  >
                    {label}
                  </td>
                  {counts.map((c, i) => (
                    // biome-ignore lint/suspicious/noArrayIndexKey: the columns are fixed.
                    <td key={i} className={num}>
                      {typeof c === "number" ? number.format(c) : c}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

/** Whether the run has used anything yet: the card shows from then on, whatever the run's state. */
export function hasUsage(usage: Usage | undefined): usage is Usage {
  if (!usage) return false;
  return (
    usage.models.length > 0 || usage.tools.length > 0 || Object.values(usage.services).some((n) => n > 0)
  );
}

/** Seconds from `since` to `until`, or to now while the run goes on, counted in the browser every second so
 * the time never jumps back between two reads of the run. */
function useSpan(since: string | null, until: string | null): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (until) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [until]);
  if (!since) return 0;
  return ((until ? Date.parse(until) : now) - Date.parse(since)) / 1000;
}

export function RunUsage({
  usage,
  since,
  until,
}: {
  usage: Usage;
  /** Where the run's time starts: the same start as the run's live timer and its "Finished in". */
  since: string | null;
  /** When the run ended; null while it goes on. */
  until: string | null;
}) {
  const seconds = useSpan(since, until);
  const calls = usage.models.reduce((n, m) => n + m.calls, 0);
  const tokens = usage.models.reduce((n, m) => n + m.input_tokens + m.output_tokens, 0);
  const toolCalls = usage.tools.reduce((n, t) => n + t.calls, 0);
  const parts = [
    plural(calls, "model call", "model calls"),
    `${shortCount(tokens)} tokens`,
    plural(toolCalls, "tool call", "tool calls"),
    // An older run's counts cover only its later follow-ups, so the run's time would not match them.
    ...(usage.partial ? ["follow-ups only"] : [clock(seconds)]),
  ];
  return (
    <details className="group rounded-lg border border-border bg-card text-sm">
      <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-2 gap-y-1 rounded-lg px-4 py-2.5 text-muted-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden="true"
          className="size-4 shrink-0 text-brand transition-transform duration-200 ease-[var(--ease-out)] group-open:rotate-90"
        />
        <span className="font-semibold text-ink-strong">Usage</span>
        {parts.map((p) => (
          <span key={p} className="contents">
            <span aria-hidden="true">{" · "}</span>
            <span className="font-mono text-[0.8125rem] tabular-nums">{p}</span>
          </span>
        ))}
      </summary>
      <div className="grid gap-5 border-t border-border px-4 pb-4 pt-3">
        <div className="grid gap-5 md:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,1fr)]">
          <Table
            name="Models"
            columns={["Name", "Calls", "Tokens in", "Tokens out"]}
            rows={usage.models.map((m) => [
              isAfter() ? modelName(m.name) : m.name,
              m.calls,
              m.input_tokens,
              m.output_tokens,
            ])}
          />
          <Table name="Tools" columns={["Name", "Calls"]} rows={usage.tools.map((t) => [t.name, t.calls])} />
          <Table
            name="Outside services"
            words
            columns={["Service", "Calls"]}
            rows={SERVICES.map((s) => [s.name, usage.services[s.key]])}
          />
        </div>
        <p className="text-xs text-muted-foreground">
          {usage.partial
            ? "This run started before usage was counted: these numbers are only its later follow-ups. "
            : ""}
          All on free tiers. Saved with the run.
        </p>
      </div>
    </details>
  );
}
