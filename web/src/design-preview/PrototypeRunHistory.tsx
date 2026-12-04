// PROTOTYPE for ticket #33 (run history), throwaway, never merge. Three variants of where this browser's
// past runs sit, switchable with ?history=A|B|C on any page. The runs are made up; clicking one opens the
// design preview's evidence screen in place of a real run.
import { type ReactNode, useEffect, useState } from "react";
import { cn } from "@/lib/utils";

type Status = "proposing" | "running" | "done" | "failed";

interface PastRun {
  id: string;
  description: string;
  started: string;
  status: Status;
}

const RUNS: PastRun[] = [
  {
    id: "r6",
    description: "AI support agent for B2B SaaS help desks",
    started: "Today, 14:02",
    status: "running",
  },
  {
    id: "r5",
    description: "Voice agent that answers clinic phone calls",
    started: "Today, 10:41",
    status: "done",
  },
  { id: "r4", description: "AI SDR that books meetings from LinkedIn", started: "Yesterday", status: "done" },
  { id: "r3", description: "Meeting notes agent for sales teams", started: "2 Dec", status: "failed" },
  { id: "r2", description: "AI support agent for Shopify stores", started: "1 Dec", status: "done" },
  {
    id: "r1",
    description: "Contract review agent for small law firms",
    started: "28 Nov",
    status: "proposing",
  },
];

const STATUS_TEXT: Record<Status, string> = {
  proposing: "Choosing competitors",
  running: "Searching",
  done: "Finished",
  failed: "Stopped",
};

const STATUS_DOT: Record<Status, string> = {
  proposing: "bg-brand",
  running: "bg-brand animate-pulse",
  done: "bg-emerald-600",
  failed: "bg-red-600",
};

const VARIANTS = [
  { key: "A", name: "Left sidebar" },
  { key: "B", name: "History menu" },
  { key: "C", name: "On the start page" },
] as const;
type VariantKey = (typeof VARIANTS)[number]["key"];

function firstWords(text: string, words = 6): string {
  const all = text.split(/\s+/);
  return all.length > words ? `${all.slice(0, words).join(" ")}…` : text;
}

let selected: string | null = null;

function openRun(id: string) {
  selected = id;
  window.location.hash = "#/design-preview/evidence";
  window.dispatchEvent(new Event("history-run"));
}

function useCurrentRun(): string | null {
  const [run, setRun] = useState(selected);
  useEffect(() => {
    const on = () => setRun(window.location.hash.startsWith("#/design-preview") ? selected : null);
    window.addEventListener("history-run", on);
    window.addEventListener("hashchange", on);
    return () => {
      window.removeEventListener("history-run", on);
      window.removeEventListener("hashchange", on);
    };
  }, []);
  return run;
}

function StatusDot({ status }: { status: Status }) {
  return <span aria-hidden="true" className={cn("size-2 shrink-0 rounded-full", STATUS_DOT[status])} />;
}

/** One run in a list: its first words, then when it started and its status. */
function RunRow({ run, current, onOpen }: { run: PastRun; current: boolean; onOpen: () => void }) {
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-current={current ? "page" : undefined}
      className="flex w-full flex-col gap-0.5 rounded-md px-3 py-2 text-left hover:bg-secondary aria-[current=page]:bg-secondary"
    >
      <span className="truncate text-[0.875rem] text-ink-strong">{firstWords(run.description)}</span>
      <span className="flex items-center gap-1.5 text-[0.75rem] text-muted-foreground">
        <StatusDot status={run.status} />
        {STATUS_TEXT[run.status]} · {run.started}
      </span>
    </button>
  );
}

function NewRunButton({ className }: { className?: string }) {
  return (
    <a
      href="#/"
      className={cn(
        "flex items-center gap-2 rounded-md border border-border px-3 py-2 text-[0.875rem] font-semibold text-ink-strong no-underline hover:bg-secondary",
        className,
      )}
    >
      <span aria-hidden="true">+</span> New run
    </a>
  );
}

/** A: a left sidebar like a chat app. On a phone it hides behind a "Your runs" button. */
function VariantA({ children }: { children: ReactNode }) {
  const current = useCurrentRun();
  const [open, setOpen] = useState(false);
  const list = (
    <nav aria-label="Your runs" className="flex flex-col gap-3">
      <NewRunButton />
      <p className="px-3 text-[0.75rem] font-semibold uppercase tracking-wide text-muted-foreground">
        Your runs
      </p>
      <div className="flex flex-col gap-0.5">
        {RUNS.map((r) => (
          <RunRow
            key={r.id}
            run={r}
            current={r.id === current}
            onOpen={() => {
              openRun(r.id);
              setOpen(false);
            }}
          />
        ))}
      </div>
    </nav>
  );
  return (
    <div className="flex gap-8">
      <aside className="hidden w-64 shrink-0 lg:block">
        <div className="sticky top-24">{list}</div>
      </aside>
      <div className="min-w-0 flex-1">
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="mb-4 rounded-md border border-border px-3 py-1.5 text-[0.8125rem] lg:hidden"
        >
          ☰ Your runs
        </button>
        {children}
      </div>
      {open ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label="Close"
            className="absolute inset-0 bg-black/30"
            onClick={() => setOpen(false)}
          />
          <div className="absolute inset-y-0 left-0 w-72 max-w-[85vw] overflow-y-auto bg-background p-4 shadow-xl">
            {list}
          </div>
        </div>
      ) : null}
    </div>
  );
}

/** B: no sidebar. A "History" button at the top of the page opens a short list over the page. */
function VariantB({ children }: { children: ReactNode }) {
  const current = useCurrentRun();
  const [open, setOpen] = useState(false);
  return (
    <div className="flex flex-col gap-4">
      <div className="relative flex justify-end">
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
          className="flex items-center gap-2 rounded-md border border-border px-3 py-1.5 text-[0.8125rem] font-semibold text-ink-strong hover:bg-secondary"
        >
          History <span className="text-muted-foreground">({RUNS.length})</span> ▾
        </button>
        {open ? (
          <div className="absolute right-0 top-full z-30 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-lg border border-border bg-background p-2 shadow-lg">
            <div className="flex max-h-[60vh] flex-col gap-0.5 overflow-y-auto">
              {RUNS.map((r) => (
                <RunRow
                  key={r.id}
                  run={r}
                  current={r.id === current}
                  onOpen={() => {
                    openRun(r.id);
                    setOpen(false);
                  }}
                />
              ))}
            </div>
            <NewRunButton className="mt-2" />
          </div>
        ) : null}
      </div>
      {children}
    </div>
  );
}

/** C: nothing around the page. The start page lists past runs as a table under the box to start one. */
function VariantC({ children }: { children: ReactNode }) {
  const onStart = window.location.hash === "" || window.location.hash === "#/";
  if (!onStart) {
    return (
      <div className="flex flex-col gap-4">
        <a href="#/" className="text-[0.8125rem] text-muted-foreground">
          ← All runs
        </a>
        {children}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-10">
      {children}
      <section aria-labelledby="past-runs" className="flex flex-col gap-3">
        <h2 id="past-runs" className="text-[1.0625rem] font-semibold text-ink-strong">
          Your past runs
        </h2>
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full min-w-[520px] text-left text-[0.875rem]">
            <thead className="bg-secondary text-[0.75rem] text-muted-foreground">
              <tr>
                <th className="px-4 py-2 font-semibold">Product</th>
                <th className="px-4 py-2 font-semibold">Started</th>
                <th className="px-4 py-2 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody>
              {RUNS.map((r) => (
                <tr
                  key={r.id}
                  onClick={() => openRun(r.id)}
                  className="cursor-pointer border-t border-border hover:bg-secondary"
                >
                  <td className="px-4 py-3 text-ink-strong">{r.description}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{r.started}</td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <span className="flex items-center gap-1.5">
                      <StatusDot status={r.status} />
                      {STATUS_TEXT[r.status]}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Switcher({ current }: { current: VariantKey }) {
  const at = VARIANTS.findIndex((v) => v.key === current);
  const go = (step: number) => {
    const next = VARIANTS[(at + step + VARIANTS.length) % VARIANTS.length].key;
    const url = new URL(window.location.href);
    url.searchParams.set("history", next);
    window.history.replaceState(null, "", url);
    window.dispatchEvent(new Event("history-variant"));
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
  return (
    <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-3 rounded-full bg-black px-4 py-2 text-[0.8125rem] text-white shadow-lg">
      <button
        type="button"
        aria-label="Previous variant"
        className="-my-1 rounded-full px-3 py-1 hover:bg-white/20"
        onClick={() => go(-1)}
      >
        ←
      </button>
      <span>
        {current} ({VARIANTS[at].name})
      </span>
      <button
        type="button"
        aria-label="Next variant"
        className="-my-1 rounded-full px-3 py-1 hover:bg-white/20"
        onClick={() => go(1)}
      >
        →
      </button>
    </div>
  );
}

function readVariant(): VariantKey | null {
  const v = new URLSearchParams(window.location.search).get("history");
  return VARIANTS.some((x) => x.key === v) ? (v as VariantKey) : null;
}

/** Wraps the page in the chosen variant when ?history= is set; otherwise the page as it is. */
export function RunHistoryPrototype({ children }: { children: ReactNode }) {
  const [variant, setVariant] = useState(readVariant());
  useEffect(() => {
    const on = () => setVariant(readVariant());
    window.addEventListener("history-variant", on);
    return () => window.removeEventListener("history-variant", on);
  }, []);
  if (!variant || !(import.meta as { env?: { DEV?: boolean } }).env?.DEV) return <>{children}</>;
  const Variant = { A: VariantA, B: VariantB, C: VariantC }[variant];
  return (
    <>
      <Variant>{children}</Variant>
      <Switcher current={variant} />
    </>
  );
}
