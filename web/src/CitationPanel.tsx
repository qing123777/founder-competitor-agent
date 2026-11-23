import { useEffect, useRef, useState } from "react";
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
      {range ? null : <p className="muted">The quote was not found on the saved page.</p>}
      <div className="saved-page">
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
    <aside className="citation-panel" role="dialog" aria-modal="false" aria-labelledby="citation-heading">
      <header className="citation-head">
        <h2 id="citation-heading">Citation {claim.citation}</h2>
        <button type="button" ref={closeRef} className="close" onClick={onClose}>
          Close
        </button>
      </header>
      <p>
        <span className="value">{claim.value_text}</span> <span className="muted">({claim.company})</span>
      </p>

      <dl className="source-details">
        <dt>Source type</dt>
        <dd>{source.source_type}</dd>
        <dt>Access state</dt>
        <dd>{source.access_state}</dd>
        <dt>Page date</dt>
        <dd>{source.page_date ?? "No date on the page"}</dd>
        <dt>Read</dt>
        <dd>
          <time dateTime={source.read_at}>{formatReadTime(source.read_at)}</time>
        </dd>
      </dl>

      {unreachable ? (
        <p className="muted">
          The agent could not reach this page when it tried{claim.reason ? `: ${claim.reason}` : "."}
        </p>
      ) : null}
      {live ? (
        <a href={liveQuoteUrl(source.url, claim.quote)} target="_blank" rel="noopener noreferrer">
          {claim.quote ? "Open the live page at the quote" : "Open the live page"}
        </a>
      ) : (
        <p className="muted">No live page to open: the site turned the agent away.</p>
      )}

      <SupportCheck check={claim.support_check} rounds={claim.rounds_used} />

      <section aria-labelledby="saved-heading">
        <h3 id="saved-heading">Our saved page</h3>
        {!source.has_saved_page ? (
          <p className="muted">No saved page: the agent could not read this page.</p>
        ) : page.status === "loading" ? (
          <p className="muted">Loading the saved page…</p>
        ) : page.status === "failed" ? (
          <p role="alert">{page.error}</p>
        ) : (
          <SavedPage text={page.text} quote={claim.quote} />
        )}
      </section>
    </aside>
  );
}
