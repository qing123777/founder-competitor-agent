import { Menu, Plus } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { listRuns, type RunSummary } from "./api";
import { cn } from "./lib/utils";

export interface RunHistoryApi {
  listRuns: () => Promise<RunSummary[]>;
}

const realApi: RunHistoryApi = { listRuns };

// Cobalt only where the founder acts (DESIGN.md): a run waiting for them to confirm its competitors.
const STATUS: Record<RunSummary["status"], { text: string; dot: string }> = {
  proposing: { text: "Choosing competitors", dot: "bg-muted-foreground animate-pulse" },
  awaiting_confirmation: { text: "Waiting for you", dot: "bg-brand" },
  running: { text: "Searching", dot: "bg-muted-foreground animate-pulse" },
  done: { text: "Finished", dot: "bg-ink-strong" },
  failed: { text: "Stopped", dot: "bg-destructive" },
};

const ENDED: RunSummary["status"][] = ["done", "failed"];
/** How often the list is checked again while one of its runs goes on, so its status does not go stale. */
const POLL_MS = 5_000;
const WORDS = 6;

function firstWords(text: string): string {
  const words = text.trim().split(/\s+/);
  return words.length > WORDS ? `${words.slice(0, WORDS).join(" ")}…` : text.trim();
}

function startedAt(iso: string): string {
  const d = new Date(iso);
  const sameDay = d.toDateString() === new Date().toDateString();
  return sameDay
    ? d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
    : d.toLocaleDateString(undefined, {
        day: "numeric",
        month: "short",
        year: d.getFullYear() === new Date().getFullYear() ? undefined : "numeric",
      });
}

/** The runs this browser made (#33): "New run", then the runs newest first. `currentId` is the open run. */
function RunList({
  runs,
  failed,
  currentId,
  onOpen,
  onRetry,
}: {
  runs: RunSummary[] | null;
  failed: boolean;
  currentId: string | null;
  onOpen: (id: string) => void;
  onRetry: () => void;
}) {
  return (
    <nav aria-label="Your runs" className="flex flex-col gap-3">
      <a
        href="#/"
        className="flex items-center gap-2 rounded-md border border-border px-3 py-2 text-[0.875rem] font-semibold text-ink-strong no-underline hover:bg-secondary"
      >
        <Plus aria-hidden="true" className="size-4" /> New run
      </a>
      <p className="px-3 text-[0.75rem] font-semibold tracking-wide text-muted-foreground uppercase">
        Your runs
      </p>
      {failed ? (
        <p className="flex items-center gap-2 px-3 text-[0.8125rem] text-destructive">
          Could not load your runs.
          <button type="button" onClick={onRetry} className="underline">
            Try again
          </button>
        </p>
      ) : null}
      {!failed && runs && runs.length === 0 ? (
        <p className="px-3 text-[0.8125rem] text-muted-foreground">No runs yet.</p>
      ) : null}
      <div className="flex flex-col gap-0.5">
        {(runs ?? []).map((r) => (
          <button
            key={r.id}
            type="button"
            onClick={() => onOpen(r.id)}
            aria-current={r.id === currentId ? "page" : undefined}
            className="flex w-full flex-col gap-0.5 rounded-md px-3 py-2 text-left hover:bg-secondary aria-[current=page]:bg-brand-soft"
          >
            <span className="truncate text-[0.875rem] text-ink-strong">
              {firstWords(r.product_description)}
            </span>
            <span className="flex items-center gap-1.5 text-[0.75rem] text-muted-foreground">
              <span aria-hidden="true" className={cn("size-2 shrink-0 rounded-full", STATUS[r.status].dot)} />
              {STATUS[r.status].text} · <span className="font-mono">{startedAt(r.created_at)}</span>
            </span>
          </button>
        ))}
      </div>
    </nav>
  );
}

/**
 * The run history beside the page (`children`), like a chat app's conversation list (picked by the user on 2026-12-04,
 * variant A on branch `prototype-33-history`). On a phone it hides behind a "Your runs" button that opens
 * it as a drawer. The list loads again whenever another run opens, so a new run appears at the top, and every few seconds
 * while one of its runs goes on.
 */
export function RunHistory({
  currentId,
  onOpen,
  api = realApi,
  children,
}: {
  currentId: string | null;
  onOpen: (id: string) => void;
  api?: RunHistoryApi;
  children?: ReactNode;
}) {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const drawer = useRef<HTMLDivElement>(null);

  // biome-ignore lint/correctness/useExhaustiveDependencies: `currentId` and `attempt` are reload triggers.
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      try {
        const r = await api.listRuns();
        if (cancelled) return;
        setRuns(r);
        setFailed(false);
        if (r.some((run) => !ENDED.includes(run.status))) timer = setTimeout(load, POLL_MS);
      } catch {
        if (!cancelled) setFailed(true);
      }
    };
    load();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [api, currentId, attempt]);

  const close = () => {
    setOpen(false);
    trigger.current?.focus();
  };
  // The phone drawer is a dialog: it takes the focus, and Escape or going to another page ("New run") closes it.
  // The listeners are added once per opening: swapped on each render, the hashchange one would be removed by
  // the render that the hash change itself causes, before the browser calls it.
  useEffect(() => {
    if (!open) return;
    const shut = () => {
      setOpen(false);
      trigger.current?.focus();
    };
    drawer.current?.querySelector<HTMLElement>("a, button")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") shut();
    };
    document.addEventListener("keydown", onKey);
    window.addEventListener("hashchange", shut);
    return () => {
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("hashchange", shut);
    };
  }, [open]);

  const openRun = (id: string) => {
    close();
    onOpen(id);
  };
  const list = (
    <RunList
      runs={runs}
      failed={failed}
      currentId={currentId}
      onOpen={openRun}
      onRetry={() => setAttempt((a) => a + 1)}
    />
  );
  return (
    <div className="flex flex-1 gap-8">
      <aside className="hidden w-64 shrink-0 lg:block">
        <div className="sticky top-24 max-h-[calc(100dvh-7rem)] overflow-y-auto">{list}</div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <button
          ref={trigger}
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(true)}
          className="mb-4 flex items-center gap-1.5 self-start rounded-md border border-border px-3 py-1.5 text-[0.8125rem] lg:hidden"
        >
          <Menu aria-hidden="true" className="size-4" /> Your runs
        </button>
        {children}
      </div>
      {open ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label="Close your runs"
            className="absolute inset-0 bg-ink-strong/30"
            onClick={close}
          />
          <div
            ref={drawer}
            role="dialog"
            aria-modal="true"
            aria-label="Your runs"
            className="absolute inset-y-0 left-0 w-72 max-w-[85vw] overflow-y-auto bg-background p-4 shadow-xl"
          >
            {list}
          </div>
        </div>
      ) : null}
    </div>
  );
}
