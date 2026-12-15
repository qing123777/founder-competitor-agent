import { ChevronDown, ExternalLink, X } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { LabelTag } from "@/components/LabelTag";
import { Button } from "@/components/ui/button";
import { QuoteMarkdown } from "@/prototype/QuoteMarkdown";
import { isAfter } from "@/prototype/variant";
import type { Claim } from "./api";
import { findQuote, liveQuoteUrl } from "./citation";
import { SupportCheck } from "./SupportCheck";

interface Props {
  claim: Claim;
  /** Loads the cleaned text of the claim's saved page. */
  loadSavedPage: (sourceId: number) => Promise<string>;
  onClose: () => void;
}

type PageState =
  | { status: "loading" }
  | { status: "loaded"; text: string }
  | { status: "failed"; error: string };

const formatReadTime = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

const note = "text-xs text-muted-foreground";

/** Our saved page as plain text, with the quote highlighted. The page is untrusted, so it is never rendered
 * as HTML: React escapes the text, and no script on the page can run. */
function SavedPage({ text, quote }: { text: string; quote: string }) {
  const markRef = useRef<HTMLElement>(null);
  const range = findQuote(text, quote);
  const start = range?.[0];
  // biome-ignore lint/correctness/useExhaustiveDependencies: scroll again whenever the highlight moves
  useEffect(() => {
    markRef.current?.scrollIntoView?.({ block: "center" });
  }, [start]);
  return (
    <>
      {range ? null : <p className={note}>The quote was not found on the saved page.</p>}
      <div className="saved-page max-h-[50vh] overflow-y-auto whitespace-pre-wrap rounded-md border border-border bg-muted p-3 text-[0.8125rem] leading-relaxed [overflow-wrap:anywhere]">
        {range ? (
          <>
            {text.slice(0, range[0])}
            <mark ref={markRef}>{text.slice(range[0], range[1])}</mark>
            {text.slice(range[1])}
          </>
        ) : (
          text
        )}
      </div>
    </>
  );
}

/** The lines around the quote on the saved page: two before, two after, without the page's markdown marks. */
function inContext(text: string, range: [number, number]): [string, string, string] {
  const clean = (t: string) => (isAfter() ? t : t.replace(/^#+ /gm, "")).replace(/\n{3,}/g, "\n\n");
  return [
    clean(text.slice(0, range[0]).split("\n").slice(-3).join("\n")),
    text.slice(range[0], range[1]),
    clean(text.slice(range[1]).split("\n").slice(0, 3).join("\n")),
  ];
}

const SOURCE: Record<string, string> = {
  official: "Official page",
  "third-party": "Third-party page",
  "archived copy": "Archived copy",
};

/** The side panel a citation opens. Most important first (decided by the owner 2026-12-15): the fact and its
 * label with the reason, then what the page says around the quote with a live link, then one line on the
 * source. How it was checked and our saved copy of the page are folded until the founder opens them. */
export function CitationPanel({ claim, loadSavedPage, onClose }: Props) {
  const { source } = claim;
  const [page, setPage] = useState<PageState>({ status: "loading" });
  const [showSaved, setShowSaved] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    if (!source.has_saved_page) return;
    let stale = false;
    setPage({ status: "loading" });
    loadSavedPage(source.id).then(
      (text) => !stale && setPage({ status: "loaded", text }),
      (e: Error) => !stale && setPage({ status: "failed", error: e.message }),
    );
    return () => {
      stale = true;
    };
  }, [source.id, source.has_saved_page, loadSavedPage]);

  // Blocked: the site turned the agent away, so no live link. Unreachable: nobody refused, the page just
  // could not be got at, so the link stays (it may work now). Reversible choice, made at the #3/#9 merge.
  const live = source.access_state !== "blocked";
  const unreachable = source.access_state === "unreachable";
  const range = page.status === "loaded" && claim.quote ? findQuote(page.text, claim.quote) : null;
  const around = page.status === "loaded" && range ? inContext(page.text, range) : null;
  const host = (() => {
    try {
      return new URL(source.url).hostname.replace(/^www\./, "");
    } catch {
      return source.url;
    }
  })();

  return (
    <aside
      className="animate-panel-in fixed inset-y-0 right-0 z-20 flex w-full max-w-[480px] flex-col overflow-y-auto border-l border-border bg-background shadow-[0_0_0_1px_oklch(0_0_0/0.02),-12px_0_32px_-8px_oklch(0_0_0/0.14)]"
      role="dialog"
      aria-modal="false"
      aria-label={`Citation ${claim.citation}`}
    >
      <header className="sticky top-0 z-[1] flex items-center justify-between gap-2 border-b border-border bg-background/95 px-5 py-3 backdrop-blur-sm">
        <h2 className="text-sm font-semibold text-ink-strong">
          {claim.company}
          {claim.plan ? ` · ${claim.plan}` : ""}
          <span className="ml-2 font-mono text-xs font-normal tabular-nums text-muted-foreground">
            [{claim.citation}]
          </span>
        </h2>
        <Button ref={closeRef} type="button" variant="ghost" size="sm" onClick={onClose}>
          <X aria-hidden="true" />
          Close
        </Button>
      </header>

      <div className="grid gap-6 px-5 py-5">
        <div className="grid gap-2">
          <p className="text-lg font-semibold leading-snug text-ink-strong">{claim.value_text}</p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <LabelTag label={claim.label} />
            {claim.reason ? <span className="text-[0.8125rem] text-foreground">{claim.reason}</span> : null}
          </div>
        </div>

        <div className="grid gap-2">
          <h3 className="text-xs font-medium text-muted-foreground">What the page says</h3>
          {claim.quote && isAfter() && around ? (
            <QuoteMarkdown before={around[0]} quote={around[1]} after={around[2]} />
          ) : claim.quote ? (
            <p className="whitespace-pre-wrap rounded-md bg-muted px-3 py-2.5 text-[0.8125rem] leading-relaxed [overflow-wrap:anywhere]">
              {around ? (
                <>
                  {around[0]}
                  <mark>{around[1]}</mark>
                  {around[2]}
                </>
              ) : (
                <>“{claim.quote}”</>
              )}
            </p>
          ) : null}
          {unreachable ? (
            <p className={note}>
              The agent could not reach this page when it tried{claim.reason ? `: ${claim.reason}` : "."}
            </p>
          ) : null}
          {live ? (
            <a
              href={liveQuoteUrl(source.url, claim.quote, page.status === "loaded" ? page.text : undefined)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex w-fit items-center gap-1.5 rounded-md border border-input px-3 py-1.5 text-[0.8125rem] font-medium text-ink-strong no-underline transition-colors hover:bg-secondary"
            >
              {claim.quote ? "Open the live page at the quote" : "Open the live page"}
              <ExternalLink aria-hidden="true" className="size-3.5" />
            </a>
          ) : (
            <p className={note}>No live page to open: the site turned the agent away.</p>
          )}
          <p className={note}>
            {SOURCE[source.source_type] ?? source.source_type} on {host} · read{" "}
            <time dateTime={source.read_at}>{formatReadTime(source.read_at)}</time> ·{" "}
            {source.page_date ? `page dated ${source.page_date}` : "no date on the page"}
          </p>
        </div>

        <div className="grid divide-y divide-border border-y border-border">
          <Fold title="How it was checked">
            <SupportCheck check={claim.support_check} rounds={claim.rounds_used} heading={false} />
          </Fold>
          <Fold title="Our saved copy of the page" onToggle={setShowSaved}>
            {!source.has_saved_page ? (
              <p className={note}>No saved page: the agent could not read this page.</p>
            ) : !showSaved ? null : page.status === "loading" ? (
              <output className="block h-32 animate-pulse rounded-md bg-muted">
                <span className="sr-only">Loading the saved page…</span>
              </output>
            ) : page.status === "failed" ? (
              <p role="alert" className="text-xs text-destructive">
                {page.error}
              </p>
            ) : (
              <SavedPage text={page.text} quote={claim.quote} />
            )}
          </Fold>
        </div>
      </div>
    </aside>
  );
}

/** A section folded until the founder opens it. */
function Fold({
  title,
  children,
  onToggle,
}: {
  title: string;
  children: ReactNode;
  onToggle?: (open: boolean) => void;
}) {
  return (
    <details className="group" onToggle={(e) => onToggle?.(e.currentTarget.open)}>
      <summary className="flex cursor-pointer list-none items-center justify-between py-2.5 text-[0.8125rem] font-medium text-ink-strong [&::-webkit-details-marker]:hidden">
        {title}
        <ChevronDown
          aria-hidden="true"
          className="size-4 text-muted-foreground transition-transform group-open:rotate-180 motion-reduce:transition-none"
        />
      </summary>
      <div className="grid gap-2 pb-3">{children}</div>
    </details>
  );
}
