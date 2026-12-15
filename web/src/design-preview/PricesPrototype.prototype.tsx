/// <reference types="vite/client" />
// PROTOTYPE (branch prototype-competitor-prices, throwaway): the finished page's prices and the citation
// panel, before and after, on real data from run ecf52961. Route: #/design-preview/prices?variant=before|after
// ← / → or the bottom bar switch variants. The bar is hidden in production builds.
import { ChevronDown, ChevronLeft, ChevronRight, ExternalLink, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CitationPanel } from "@/CitationPanel";
import { findQuote, liveQuoteUrl } from "@/citation";
import { LabelTag } from "@/components/LabelTag";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { SupportCheck } from "@/SupportCheck";
import { UnitPrices } from "@/UnitPrices";
import {
  BEFORE_GROUPS,
  BEFORE_RANGES,
  COMPETITORS,
  type Competitor,
  FACTS,
  labelOf,
  PANEL_CLAIM,
  type Plan,
  SAVED_PAGE,
} from "./pricesData.prototype";

const VARIANTS = [
  { key: "before", name: "Current page" },
  { key: "after", name: "One block per competitor" },
] as const;
type Variant = (typeof VARIANTS)[number]["key"];

const variantOf = (hash: string): Variant =>
  new URLSearchParams(hash.split("?")[1] ?? "").get("variant") === "after" ? "after" : "before";

export function PricesPrototype({ hash }: { hash: string }) {
  const variant = variantOf(hash);
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div className="grid gap-8 pb-16">
      <header className="grid gap-2">
        <h1 className="text-xl font-semibold text-ink-strong">Evidence for your pricing</h1>
        <p className="max-w-[60ch] text-sm text-muted-foreground">
          An AI meeting notes assistant that joins Zoom and Google Meet calls and writes summaries for small
          sales teams
        </p>
        <p className="mt-2 rounded-md border border-border px-4 py-3 text-sm">
          <span className="font-medium text-ink-strong">Finished in 4:24</span>
          <span className="text-muted-foreground"> · 30 facts checked · 0 sent back</span>
        </p>
      </header>
      {variant === "before" ? (
        <>
          <UnitPrices groups={BEFORE_GROUPS} ranges={BEFORE_RANGES} />
          <p className="text-sm text-muted-foreground">
            Open a citation:{" "}
            <button type="button" className="underline" onClick={() => setOpen(7)}>
              [7] Goelo · Scale
            </button>
          </p>
          {open !== null ? (
            <CitationPanel
              claim={PANEL_CLAIM}
              loadSavedPage={async () => SAVED_PAGE}
              onClose={() => setOpen(null)}
            />
          ) : null}
        </>
      ) : (
        <>
          <ByCompetitor onCite={setOpen} />
          {open !== null ? <PanelAfter cite={open} onClose={() => setOpen(null)} /> : null}
        </>
      )}
      <Switcher hash={hash} current={variant} />
    </div>
  );
}

// ---------------- After: one block per competitor ----------------

const checked = FACTS.filter((f) => f[3] === "p" && f[4] !== "Contact sales");
const verifiedPrices = checked.filter((f) => f[6] === "verified").length;

function ByCompetitor({ onCite }: { onCite: (n: number) => void }) {
  return (
    <section aria-labelledby="prices-heading" className="grid gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid gap-1">
          <h2 id="prices-heading" className="text-base font-semibold text-ink-strong">
            What your competitors charge
          </h2>
          <p className="text-xs text-muted-foreground">
            From each company's own pricing page. {verifiedPrices} of {checked.length} prices verified. A{" "}
            <span className="underline decoration-line-strong decoration-dashed underline-offset-4">
              grey, dashed
            </span>{" "}
            price is on the page but not verified. Click a number to see the source.
          </p>
        </div>
        <div className="flex items-center gap-3 text-[0.8125rem]">
          <span className="inline-flex rounded-md border border-border p-0.5">
            <span className="rounded-sm bg-secondary px-2 py-1 font-medium text-ink-strong">Prices only</span>
            <span className="px-2 py-1 text-muted-foreground">Prices + all facts</span>
          </span>
          <span className="inline-flex h-8 items-center gap-1 rounded-md border border-input px-2.5 text-ink-strong">
            As on the pages <ChevronDown aria-hidden="true" className="size-3.5 text-muted-foreground" />
          </span>
        </div>
      </div>

      <div className="grid gap-y-8 border-t border-border pt-5 md:grid-cols-3 md:divide-x md:divide-border">
        {COMPETITORS.map((c, i) => (
          <CompetitorColumn key={c.name} c={c} onCite={onCite} first={i === 0} />
        ))}
      </div>

      <p className="text-xs text-muted-foreground">
        Each one charges by a different unit (user, workspace, seat), so their prices are not ranked against
        each other.
      </p>
    </section>
  );
}

function CompetitorColumn({
  c,
  onCite,
  first,
}: {
  c: Competitor;
  onCite: (n: number) => void;
  first: boolean;
}) {
  return (
    <section aria-label={c.name} className={cn("grid content-start gap-4 md:pr-8", !first && "md:pl-8")}>
      <div className="grid gap-0.5">
        <h3 className="text-[0.9375rem] font-semibold text-ink-strong">{c.name}</h3>
        <p className="text-[0.8125rem] text-foreground">{c.charges}</p>
        <a
          href={c.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex w-fit items-center gap-1 text-xs text-muted-foreground no-underline hover:text-foreground"
        >
          {new URL(c.url).hostname.replace("www.", "")}/pricing
          <ExternalLink aria-hidden="true" className="size-3" />
        </a>
      </div>
      <ol className="grid divide-y divide-border">
        {c.plans.map((p) => (
          <PlanRow key={p.name} p={p} onCite={onCite} />
        ))}
      </ol>
    </section>
  );
}

function Cite({ n, onCite }: { n: number; onCite: (n: number) => void }) {
  return (
    <button
      type="button"
      onClick={() => onCite(n)}
      className="ml-1 cursor-pointer rounded-sm px-0.5 font-mono text-[0.6875rem] tabular-nums text-muted-foreground underline decoration-line-strong underline-offset-2 hover:text-foreground"
    >
      {n}
    </button>
  );
}

function Price({
  v,
  onCite,
  suffix,
}: {
  v: { text: string; cite: number };
  onCite: (n: number) => void;
  suffix?: string;
}) {
  const ok = labelOf(v.cite) === "verified";
  return (
    <span className="inline-flex items-baseline">
      <span
        className={cn(
          "font-medium tabular-nums",
          ok
            ? "text-ink-strong"
            : "text-muted-foreground decoration-line-strong decoration-dashed underline underline-offset-4",
        )}
        title={ok ? "Verified" : "On the page, not verified"}
      >
        {v.text}
      </span>
      {suffix ? <span className="ml-1 text-xs text-muted-foreground">{suffix}</span> : null}
      <Cite n={v.cite} onCite={onCite} />
    </span>
  );
}

function PlanRow({ p, onCite }: { p: Plan; onCite: (n: number) => void }) {
  return (
    <li className="grid gap-1 py-2.5">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-sm font-medium text-ink-strong">{p.name}</span>
        <span className="grid justify-items-end text-sm">
          {p.monthly ? (
            <Price v={p.monthly} onCite={onCite} suffix={p.annual ? "monthly" : undefined} />
          ) : null}
          {p.annual ? <Price v={p.annual} onCite={onCite} suffix="billed yearly" /> : null}
          {p.none ? <span className="text-[0.8125rem] text-muted-foreground">{p.none}</span> : null}
        </span>
      </div>
      {p.gets || p.extraSeat ? (
        <p className="text-xs text-muted-foreground">
          {p.gets ? (
            <>
              {p.gets.text}
              <Cite n={p.gets.cite} onCite={onCite} />
            </>
          ) : null}
          {p.extraSeat ? (
            <>
              Extra seat {p.extraSeat.text}
              <Cite n={p.extraSeat.cite} onCite={onCite} />
            </>
          ) : null}
        </p>
      ) : null}
    </li>
  );
}

// ---------------- After: the citation panel, most important first ----------------

const PLAIN: Record<string, string> = {
  verified: "Written on the company's own pricing page.",
  unknown: "The quote is on the page, but our check could not confirm it.",
};

function PanelAfter({ cite, onClose }: { cite: number; onClose: () => void }) {
  const f = FACTS.find((x) => x[0] === cite);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  if (!f) return null;
  const [, company, plan, , value, , label] = f;
  // The prototype has one saved page (Goelo's); other citations show their value and source only.
  const claim = cite === PANEL_CLAIM.citation ? PANEL_CLAIM : null;
  const url = COMPETITORS.find((c) => c.name === company)?.url ?? "";
  const quote = claim?.quote ?? value;
  const range = claim ? findQuote(SAVED_PAGE, quote) : null;
  const around = range
    ? [
        // Whole lines around the quote, without the page's markdown marks.
        SAVED_PAGE.slice(0, range[0])
          .split("\n")
          .slice(-3)
          .join("\n")
          .replace(/^#+ /gm, ""),
        SAVED_PAGE.slice(range[0], range[1]),
        SAVED_PAGE.slice(range[1]).split("\n").slice(0, 3).join("\n"),
      ]
    : null;
  return (
    <aside
      className="animate-panel-in fixed inset-y-0 right-0 z-20 flex w-full max-w-[440px] flex-col overflow-y-auto border-l border-border bg-background shadow-[-12px_0_32px_-8px_oklch(0_0_0/0.14)]"
      role="dialog"
      aria-modal="false"
      aria-labelledby="panel-heading"
    >
      <header className="sticky top-0 z-[1] flex items-center justify-between gap-2 border-b border-border bg-background px-5 py-3">
        <h2 id="panel-heading" className="text-sm font-semibold text-ink-strong">
          {company} · {plan}
          <span className="ml-2 font-mono text-xs font-normal text-muted-foreground">[{cite}]</span>
        </h2>
        <Button ref={closeRef} type="button" variant="ghost" size="sm" onClick={onClose}>
          <X aria-hidden="true" />
          Close
        </Button>
      </header>

      <div className="grid gap-5 px-5 py-5">
        {/* 1. The fact and whether to trust it */}
        <div className="grid gap-2">
          <p className="text-lg font-semibold leading-snug text-ink-strong">{value}</p>
          <div className="flex flex-wrap items-center gap-2">
            <LabelTag label={label} />
            <span className="text-[0.8125rem] text-foreground">{PLAIN[label]}</span>
          </div>
        </div>

        {/* 2. Where it says so, in context, and the way to see it live */}
        <div className="grid gap-2">
          <p className="text-xs font-medium text-muted-foreground">What the page says</p>
          <p className="whitespace-pre-wrap rounded-md bg-muted px-3 py-2.5 text-[0.8125rem] leading-relaxed">
            {around ? (
              <>
                {around[0]}
                <mark>{around[1]}</mark>
                {around[2]}
              </>
            ) : (
              <mark>{quote}</mark>
            )}
          </p>
          <a
            href={liveQuoteUrl(url, quote, SAVED_PAGE)}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex w-fit items-center gap-1.5 rounded-md border border-input px-3 py-1.5 text-[0.8125rem] font-medium text-ink-strong no-underline hover:bg-secondary"
          >
            Open {new URL(url).hostname.replace("www.", "")} at this line
            <ExternalLink aria-hidden="true" className="size-3.5" />
          </a>
          <p className="text-xs text-muted-foreground">
            Official pricing page · read 15 Dec 2026, 07:44 · the page shows no date
          </p>
        </div>

        {/* 3. Only for the curious: folded by default */}
        <div className="grid divide-y divide-border border-y border-border">
          <Fold title="How it was checked">
            {claim ? (
              <SupportCheck check={claim.support_check} rounds={claim.rounds_used} />
            ) : (
              <p className="text-xs text-muted-foreground">
                Quote on the saved page, numbers match, NLI check.
              </p>
            )}
          </Fold>
          <Fold title="Our saved copy of the page">
            <p className="max-h-[40vh] overflow-y-auto whitespace-pre-wrap rounded-md border border-border bg-muted p-3 text-[0.8125rem] leading-relaxed">
              {SAVED_PAGE}
            </p>
          </Fold>
        </div>
      </div>
    </aside>
  );
}

function Fold({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <details className="group py-1">
      <summary className="flex cursor-pointer list-none items-center justify-between py-2 text-[0.8125rem] font-medium text-ink-strong">
        {title}
        <ChevronDown
          aria-hidden="true"
          className="size-4 text-muted-foreground transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="pb-3">{children}</div>
    </details>
  );
}

// ---------------- The floating variant bar ----------------

function Switcher({ hash, current }: { hash: string; current: Variant }) {
  const at = VARIANTS.findIndex((v) => v.key === current);
  const go = (d: number) => {
    const next = VARIANTS[(at + d + VARIANTS.length) % VARIANTS.length].key;
    window.location.hash = `${hash.split("?")[0]}?variant=${next}`;
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement | null)?.closest("input, textarea, select, [contenteditable]")) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  if (import.meta.env.PROD) return null;
  return (
    <div className="fixed bottom-4 left-1/2 z-[60] flex -translate-x-1/2 items-center gap-1 rounded-full bg-neutral-900 p-1 text-sm text-white shadow-[0_6px_24px_rgb(0_0_0/0.3)]">
      <button
        type="button"
        aria-label="Previous variant"
        onClick={() => go(-1)}
        className="grid size-8 cursor-pointer place-items-center rounded-full hover:bg-white/15"
      >
        <ChevronLeft className="size-4" />
      </button>
      <span className="px-2 whitespace-nowrap">
        {current === "before" ? "Before" : "After"} · {VARIANTS[at].name}
      </span>
      <button
        type="button"
        aria-label="Next variant"
        onClick={() => go(1)}
        className="grid size-8 cursor-pointer place-items-center rounded-full hover:bg-white/15"
      >
        <ChevronRight className="size-4" />
      </button>
    </div>
  );
}
