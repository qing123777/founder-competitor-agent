import { ExternalLink, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { LabelTag } from "@/components/LabelTag";
import { Button } from "@/components/ui/button";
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

/** The side panel a citation opens: the saved page with the quote highlighted, a live link to the quote,
 * the source details and what the evaluator agent did. */
export function CitationPanel({ claim, loadSavedPage, onClose }: Props) {
  const { source } = claim;
  const [page, setPage] = useState<PageState>({ status: "loading" });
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

  return (
    <aside
      className="animate-panel-in fixed inset-y-0 right-0 z-20 flex w-full max-w-[480px] flex-col overflow-y-auto border-l border-border bg-background shadow-[0_0_0_1px_oklch(0_0_0/0.02),-12px_0_32px_-8px_oklch(0_0_0/0.14)]"
      role="dialog"
      aria-modal="false"
      aria-labelledby="citation-heading"
    >
      <header className="sticky top-0 z-[1] flex items-center justify-between gap-2 border-b border-border bg-background/95 px-5 py-3 backdrop-blur-sm">
        <h2 id="citation-heading" className="font-mono text-sm font-semibold tabular-nums">
          Citation {claim.citation}
        </h2>
        <Button ref={closeRef} type="button" variant="ghost" size="sm" onClick={onClose}>
          <X aria-hidden="true" />
          Close
        </Button>
      </header>

      <div className="grid gap-6 px-5 py-5">
        <div className="grid gap-2">
          <p className="text-xs text-muted-foreground">
            {claim.company} · {claim.plan}
          </p>
          <p className="text-lg font-semibold leading-snug text-ink-strong">{claim.value_text}</p>
          <LabelTag label={claim.label} />
          {claim.quote ? (
            <blockquote className="border-l-0 text-[0.8125rem] text-muted-foreground">
              “{claim.quote}”
            </blockquote>
          ) : null}
        </div>

        <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-1.5 border-y border-border py-4 text-[0.8125rem]">
          <dt className="text-muted-foreground">Source type</dt>
          <dd>{source.source_type}</dd>
          <dt className="text-muted-foreground">Access state</dt>
          <dd>{source.access_state}</dd>
          <dt className="text-muted-foreground">Page date</dt>
          <dd className="font-mono text-xs leading-5">{source.page_date ?? "No date on the page"}</dd>
          <dt className="text-muted-foreground">Read</dt>
          <dd className="font-mono text-xs leading-5">
            <time dateTime={source.read_at}>{formatReadTime(source.read_at)}</time>
          </dd>
        </dl>

        <div className="grid gap-2">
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
        </div>

        <SupportCheck check={claim.support_check} rounds={claim.rounds_used} />

        <section aria-labelledby="saved-heading" className="grid gap-2">
          <h3 id="saved-heading" className="text-[0.8125rem] font-semibold">
            Our saved page
          </h3>
          {!source.has_saved_page ? (
            <p className={note}>No saved page: the agent could not read this page.</p>
          ) : page.status === "loading" ? (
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
        </section>
      </div>
    </aside>
  );
}
