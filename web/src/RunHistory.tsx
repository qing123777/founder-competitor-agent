import { Menu, PanelLeftClose, PanelLeftOpen, Plus } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { isEnded, isLive, listRuns, type RunSummary } from "./api";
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

/** Where the browser remembers that the founder folded the sidebar to a rail. */
const COLLAPSED_KEY = "run-history-collapsed";

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === "1";
  } catch {
    return false; // storage blocked: start open
  }
}

function writeCollapsed(collapsed: boolean) {
  try {
    if (collapsed) localStorage.setItem(COLLAPSED_KEY, "1");
    else localStorage.removeItem(COLLAPSED_KEY);
  } catch {
    // storage blocked: the choice lasts for this page only
  }
}

/** The open run's page fires this when its run changes status, so the list shows it at once rather than at its
 * next check, which can be up to `POLL_MS` later (or never, once no run goes on). */
export const RUN_STATUS_CHANGED = "scout:run-status-changed";

/** How often the list is checked again while one of its runs goes on by itself, so its status does not go stale. */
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
              <span
                aria-hidden="true"
                className={cn(
                  "size-2 shrink-0 rounded-full",
                  r.outside_scope ? "bg-muted-foreground" : STATUS[r.status].dot,
                )}
              />
              {r.outside_scope ? "Outside scope" : STATUS[r.status].text} ·{" "}
              <span className="font-mono">{startedAt(r.created_at)}</span>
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
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const fold = (next: boolean) => {
    setCollapsed(next);
    writeCollapsed(next);
  };
  useEffect(() => {
    const reload = () => setAttempt((a) => a + 1);
    window.addEventListener(RUN_STATUS_CHANGED, reload);
    return () => window.removeEventListener(RUN_STATUS_CHANGED, reload);
  }, []);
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
        // The open run can also change because the founder acts on its page (confirming starts the search).
        const moving = (run: RunSummary) =>
          isLive(run.status) || (run.id === currentId && !isEnded(run.status));
        if (r.some(moving)) timer = setTimeout(load, POLL_MS);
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

  const close = useCallback(() => {
    setOpen(false);
    trigger.current?.focus();
  }, []);
  // The phone drawer is a dialog: it takes the focus, and Escape or going to another page ("New run") closes it.
  // The listeners are added once per opening: swapped on each render, the hashchange one would be removed by
  // the render that the hash change itself causes, before the browser calls it.
  useEffect(() => {
    if (!open) return;
    drawer.current?.querySelector<HTMLElement>("a, button")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    document.addEventListener("keydown", onKey);
    window.addEventListener("hashchange", close);
    return () => {
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("hashchange", close);
    };
  }, [open, close]);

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
  const railButton =
    "grid size-9 place-items-center rounded-md text-muted-foreground no-underline hover:bg-secondary hover:text-foreground";
  return (
    // At wide widths the sidebar sits flush with the window's left edge, below the header; the page beside it
    // keeps its own centred width. The founder can fold it to a narrow rail (remembered in this browser).
    <div className="flex flex-1">
      {/* Under the header: 4rem plus its 1px border. A 1px overlap made the start page scroll. */}
      <aside
        aria-label="Run history"
        className={cn(
          "sticky top-[calc(4rem+1px)] hidden h-[calc(100dvh-4rem-1px)] shrink-0 border-r border-border lg:block",
          collapsed ? "w-14" : "w-72",
        )}
      >
        {collapsed ? (
          <div className="flex flex-col items-center gap-2 py-4">
            <button
              type="button"
              aria-label="Show your runs"
              title="Show your runs"
              onClick={() => fold(false)}
              className={railButton}
            >
              <PanelLeftOpen aria-hidden="true" className="size-4" />
            </button>
            <a href="#/" aria-label="New run" title="New run" className={railButton}>
              <Plus aria-hidden="true" className="size-4" />
            </a>
          </div>
        ) : (
          <div className="flex h-full flex-col gap-2 overflow-y-auto px-4 py-4">
            <button
              type="button"
              aria-label="Hide your runs"
              title="Hide your runs"
              onClick={() => fold(true)}
              className={cn(railButton, "self-end")}
            >
              <PanelLeftClose aria-hidden="true" className="size-4" />
            </button>
            {list}
          </div>
        )}
      </aside>
      <div className="mx-auto flex w-full min-w-0 max-w-[1440px] flex-1 flex-col px-4 py-8 sm:px-8 sm:py-10 lg:px-12">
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
