import { ExternalLink } from "lucide-react";
import { type ReactNode, useCallback, useRef, useState } from "react";
import { LabelTag } from "@/components/LabelTag";
import { cn } from "@/lib/utils";
import { isAfter } from "@/prototype/variant";
import type { Claim } from "./api";
import { CitationPanel } from "./CitationPanel";
import { money } from "./UnitPrices";
import { unitOf } from "./units";

const BILLING: Record<string, string> = {
  monthly: "billed monthly",
  annual: "billed yearly",
  "one-off": "one-off",
};

/** A price as the page lists it, short: "€19", "Free", or the page's words when there is no figure. */
function figure(c: Claim): string {
  if (c.amount === null || c.amount === undefined) return c.value_text;
  if (Number(c.amount) === 0) return "Free";
  return money(c.currency ?? null, c.amount);
}

/** Longer than any figure ("Contact sales", "Custom pricing"): a sentence, shown as a note. */
const NOTE_LENGTH = 24;

const hasAmount = (c: Claim) => c.amount !== null && c.amount !== undefined;
const amountOf = (c: Claim) => (hasAmount(c) ? Number(c.amount) : Number.POSITIVE_INFINITY);

interface Plan {
  name: string;
  prices: Claim[];
  included: Claim[];
  /** Citations of facts that repeat a shown price, by the shown claim's id. */
  same: Record<string, number[]>;
}

interface Company {
  name: string;
  url: string | null;
  charges: string | null;
  plans: Plan[];
}

/** The facts the ladder shows: an outdated claim that another replaces is left out. */
const shown = (c: Claim) => !(c.label === "outdated" && c.replaced_by);

/** How a competitor charges, in a few words: "Per user, monthly or yearly". */
function chargesOf(priced: Claim[]): string | null {
  if (priced.length === 0) return null;
  const units = [...new Set(priced.map((c) => unitOf(c.unit)).filter((u): u is string => !!u))];
  const billing = new Set(priced.map((c) => c.billing));
  const cadence =
    billing.has("monthly") && billing.has("annual")
      ? "monthly or yearly"
      : billing.has("annual")
        ? "billed yearly"
        : billing.has("monthly")
          ? "billed monthly"
          : null;
  const how = units.length ? `Per ${units.join(", per ")}` : "One price per plan";
  return [how, cadence].filter(Boolean).join(", ");
}

/** Each competitor with its plans from cheapest to dearest, read from its checked claims. */
export function companies(claims: Claim[], names: string[] = []): Company[] {
  const order = [...names];
  for (const c of claims) if (!order.includes(c.company)) order.push(c.company);
  return order.map((name) => {
    const own = claims.filter((c) => c.company === name && shown(c));
    const plans = new Map<string, Plan>();
    for (const c of own) {
      if (c.kind !== "price" && c.kind !== "included") continue;
      const plan = plans.get(c.plan) ?? { name: c.plan, prices: [], included: [], same: {} };
      (c.kind === "price" ? plan.prices : plan.included).push(c);
      plans.set(c.plan, plan);
    }
    for (const p of plans.values()) {
      // Monthly first, then yearly, then the rest; the cheapest first within each.
      const rank = (c: Claim) => (c.billing === "monthly" ? 0 : c.billing === "annual" ? 1 : 2);
      p.prices.sort((a, b) => rank(a) - rank(b) || amountOf(a) - amountOf(b));
      // Two facts with the same price, unit, billing and label show once, with both citations.
      const seen = new Map<string, Claim>();
      p.prices = p.prices.filter((c) => {
        const key = `${figure(c)}|${unitOf(c.unit)}|${c.billing}|${c.label}`;
        const first = seen.get(key);
        if (!first) {
          seen.set(key, c);
          return true;
        }
        p.same[first.id] = [...(p.same[first.id] ?? []), c.citation];
        return false;
      });
    }
    const cheapest = (p: Plan) => Math.min(...p.prices.map(amountOf));
    const sorted = [...plans.values()].sort((a, b) => cheapest(a) - cheapest(b));
    const url =
      own.find((c) => c.source.source_type === "official")?.source.url ?? own[0]?.source.url ?? null;
    return {
      name,
      url,
      charges: chargesOf(own.filter((c) => c.kind === "price" && hasAmount(c))),
      plans: sorted,
    };
  });
}

const host = (url: string) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
};

/** What each competitor charges, one block per competitor (decided by the owner 2026-12-15): how it charges,
 * then its plans from free to custom, each price as the page lists it with its citation. A price that is not
 * verified shows its label. */
export function CompetitorPrices({
  claims,
  competitors = [],
  loadSavedPage,
  extra,
}: {
  claims: Claim[];
  competitors?: string[];
  loadSavedPage: (sourceId: number) => Promise<string>;
  /** Controls for the header row: the review's detail switch. */
  extra?: ReactNode;
}) {
  const [open, setOpen] = useState<number | null>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const close = useCallback(() => {
    setOpen(null);
    opener.current?.focus();
  }, []);
  const cite = (n: number, button: HTMLButtonElement) => {
    opener.current = button;
    setOpen(n);
  };
  const list = companies(claims, competitors);
  const prices = claims.filter((c) => c.kind === "price" && shown(c) && hasAmount(c));
  const verified = prices.filter((c) => c.label === "verified").length;
  const openClaim = open === null ? undefined : claims.find((c) => c.citation === open);

  return (
    <section aria-label="What your competitors charge" className="grid grid-cols-1 gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid gap-1">
          <h2 className="text-base font-semibold text-ink-strong">What your competitors charge</h2>
          <p className="max-w-[70ch] text-xs text-muted-foreground">
            As each company's own pages list it. {verified} of {prices.length} prices verified; a price that
            is not shows its label. Click a number to see the source.
          </p>
        </div>
        {extra}
      </div>
      <div
        className={cn(
          "grid gap-y-8 border-t border-border pt-5",
          list.length > 1 && "md:grid-cols-2 lg:grid-cols-3 lg:divide-x lg:divide-border",
        )}
      >
        {list.map((c, i) => (
          <CompanyColumn key={c.name} c={c} onCite={cite} first={i % 3 === 0} />
        ))}
      </div>
      {openClaim ? <CitationPanel claim={openClaim} loadSavedPage={loadSavedPage} onClose={close} /> : null}
    </section>
  );
}

type OnCite = (n: number, button: HTMLButtonElement) => void;

function CompanyColumn({ c, onCite, first }: { c: Company; onCite: OnCite; first: boolean }) {
  return (
    <section aria-label={c.name} className={cn("grid content-start gap-4 md:pr-8", !first && "lg:pl-8")}>
      <div className="grid gap-0.5">
        <h3 className="text-[0.9375rem] font-semibold text-ink-strong">{c.name}</h3>
        {c.charges ? <p className="text-[0.8125rem] text-foreground">{c.charges}</p> : null}
        {c.url ? (
          <a
            href={c.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex w-fit items-center gap-1 text-xs text-muted-foreground no-underline hover:text-foreground"
          >
            {host(c.url)}
            <ExternalLink aria-hidden="true" className="size-3" />
          </a>
        ) : null}
      </div>
      {c.plans.length === 0 ? (
        <p className="text-[0.8125rem] text-muted-foreground">No plans recorded for this competitor.</p>
      ) : (
        <ol className="grid divide-y divide-border">
          {c.plans.map((p) => (
            <PlanRow key={p.name} p={p} onCite={onCite} />
          ))}
        </ol>
      )}
    </section>
  );
}

function Cite({ n, onCite }: { n: number; onCite: OnCite }) {
  return (
    <button
      type="button"
      aria-label={`Citation ${n}`}
      onClick={(e) => onCite(n, e.currentTarget)}
      className="-my-1 ml-1 inline-grid min-h-6 min-w-6 cursor-pointer place-items-center rounded-sm px-1 font-mono text-[0.6875rem] tabular-nums text-muted-foreground underline decoration-line-strong underline-offset-2 hover:bg-secondary hover:text-foreground"
    >
      {n}
    </button>
  );
}

function PriceLine({ c, also = [], onCite }: { c: Claim; also?: number[]; onCite: OnCite }) {
  const unit = unitOf(c.unit);
  const free = hasAmount(c) && Number(c.amount) === 0;
  // A sentence the model saved as a price ("Prices shown in USD for the US…") reads as a note, not a figure.
  const note = !hasAmount(c) && c.value_text.length > NOTE_LENGTH;
  const detail = [unit ? `per ${unit}` : null, c.billing && !free ? BILLING[c.billing] : null]
    .filter(Boolean)
    .join(", ");
  return (
    <span className="flex flex-wrap items-baseline justify-end gap-x-1.5 text-right">
      <span
        className={
          note
            ? "max-w-56 text-left text-xs text-muted-foreground"
            : "font-medium tabular-nums text-ink-strong"
        }
      >
        {figure(c)}
      </span>
      {detail ? <span className="text-xs text-muted-foreground">{detail}</span> : null}
      {c.label !== "verified" && hasAmount(c) ? (
        <LabelTag label={c.label} className="text-[0.6875rem]" />
      ) : null}
      <span>
        <Cite n={c.citation} onCite={onCite} />
        {also.map((n) => (
          <Cite key={n} n={n} onCite={onCite} />
        ))}
      </span>
    </span>
  );
}

function PlanRow({ p, onCite }: { p: Plan; onCite: OnCite }) {
  if (isAfter()) return <PlanRowAfter p={p} onCite={onCite} />;
  return (
    <li className="grid gap-1 py-2.5">
      <div className="flex items-start justify-between gap-3">
        <span className="text-sm font-medium text-ink-strong">{p.name || "Plan not named"}</span>
        <span className="grid justify-items-end gap-1 text-sm">
          {p.prices.length ? (
            p.prices.map((c) => <PriceLine key={c.id} c={c} also={p.same[c.id]} onCite={onCite} />)
          ) : (
            <span className="text-[0.8125rem] text-muted-foreground">No price recorded</span>
          )}
        </span>
      </div>
      {p.included.length ? (
        <p className="text-xs text-muted-foreground">
          {p.included.slice(0, 2).map((c, i) => (
            <span key={c.id}>
              {i > 0 ? " · " : null}
              {c.value_text}
              <Cite n={c.citation} onCite={onCite} />
            </span>
          ))}
        </p>
      ) : null}
    </li>
  );
}

/** PROTOTYPE (after): the name and its figures on one line; long sentences saved as a price, and what the
 * plan includes, below at full width, one per line. */
function PlanRowAfter({ p, onCite }: { p: Plan; onCite: OnCite }) {
  const isNote = (c: Claim) => !hasAmount(c) && c.value_text.length > NOTE_LENGTH;
  const figures = p.prices.filter((c) => !isNote(c));
  const notes = p.prices.filter(isNote);
  return (
    <li className="grid gap-1.5 py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="text-sm font-medium text-ink-strong">{p.name || "Plan not named"}</span>
        <span className="grid justify-items-end gap-1 text-sm">
          {figures.length ? (
            figures.map((c) => <PriceLine key={c.id} c={c} also={p.same[c.id]} onCite={onCite} />)
          ) : (
            <span aria-hidden="true" className="font-bold text-ink-strong">
              –
            </span>
          )}
        </span>
      </div>
      {notes.map((c) => (
        <p key={c.id} className="max-w-[70ch] text-xs text-muted-foreground">
          {c.value_text}
          <Cite n={c.citation} onCite={onCite} />
        </p>
      ))}
      {p.included.length ? (
        <ul className="grid list-disc gap-0.5 pl-4 text-xs text-muted-foreground marker:text-line-strong">
          {p.included.slice(0, 3).map((c) => (
            <li key={c.id}>
              {c.value_text}
              <Cite n={c.citation} onCite={onCite} />
            </li>
          ))}
        </ul>
      ) : null}
    </li>
  );
}
