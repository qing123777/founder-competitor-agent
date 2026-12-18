import { Copy } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { SectionNumber } from "@/components/SectionBar";
import type { Claim, MarketRange, UnitPrice, UnitPriceGroup } from "./api";
import { CitationPanel } from "./CitationPanel";
import { type Company, companies, figure, type Plan } from "./CompetitorPrices";
import { money } from "./UnitPrices";
import { sharedUnits, unitOf } from "./units";

/** Where each label row sits in the price line's 6rem box; the line is in the middle (see `labelRows`). */
const LABEL_TOP = ["1.25rem", "3.75rem", "0.25rem", "4.75rem"];
const DOT_COLOURS = ["#1d4ed8", "#0f766e", "#b45309", "#7c3aed", "#be123c"];
const BILLED: Record<string, string> = { monthly: "monthly", annual: "yearly", "one-off": "one-off" };

/** An add-on or extra price ("$25 per extra agent", "Add-on: extra seat"), or a price saved with no plan
 * name: not a plan's price, so it stays out of these figures and the table (evaluation 2026-12-18, where
 * Chatbase's extra agents made "From $25"). The lists below still show it. */
const ADD_ON = /\b(?:add[- ]?ons?|extras?|additional|overages?|top[- ]?ups?)\b/i;
export const isAddOn = (c: Claim) =>
  c.kind === "price" && (!c.plan.trim() || ADD_ON.test(`${c.plan} ${c.value_text} ${c.unit ?? ""}`));

/** The unit prices of plans only: the unit price of an add-on, or of a part of a
 * plan's price, is not a plan's, so the shared range leaves it out. */
function planUnits(groups: UnitPriceGroup[], notPlans: Set<string>): UnitPriceGroup[] {
  return groups.map((g) => ({
    ...g,
    prices: g.prices.filter(
      (p) => p.plan.trim() && !ADD_ON.test(p.plan) && !p.claim_ids.some((id) => notPlans.has(id)),
    ),
  }));
}

/** What a quote names beside its figure ("Helpdesk $10/mo" names the helpdesk); "" for a bare "$40/mo". */
const partName = (c: Claim) =>
  (c.quote ?? "")
    .toLowerCase()
    .replace(c.plan.toLowerCase(), "")
    .replace(/\b(?:per|month|monthly|mo|year|yearly|yr|annually|billed|usd|eur|gbp)\b/g, "")
    .replace(/[^\p{L}]/gu, "");

/** Prices that are parts of a plan's whole price: Gorgias lists Starter at $40, then "Helpdesk $10/mo" and
 * "AI Agent $30/mo" inside it (run of 2026-12-18, which led with "$10"). Two prices of one plan are parts when
 * they add up to a third and each quote names a different thing, so volume tiers ("1,000 contacts $10") stay. */
function partsOf(claims: Claim[]): Claim[] {
  const cents = (c: Claim) => Math.round(Number(c.amount) * 100);
  const paid = claims.filter((c) => c.kind === "price" && priced(c) && Number(c.amount) > 0);
  const key = (c: Claim) => [c.company, c.plan, c.currency, c.billing, unitOf(c.unit)].join("|");
  return paid.filter((a) => {
    const others = paid.filter((c) => c !== a && key(c) === key(a));
    return others.some(
      (b) =>
        partName(a) &&
        partName(b) &&
        partName(a) !== partName(b) &&
        others.some((whole) => whole !== b && cents(whole) === cents(a) + cents(b)),
    );
  });
}

/** Plans ordered by what the plan itself costs: a price per resolution or seat beside it ("$290 a month,
 * $0.97 per resolution") neither leads the cell nor makes the plan look cheapest,
 * and a verified price comes before one that is not. */
function byPlanPrice(company: Company): Company {
  const flat = (c: Claim) => priced(c) && Number(c.amount) > 0 && unitOf(c.unit) === null;
  const sure = (c: Claim) => flat(c) && c.label === "verified";
  const cost = (p: Plan) => {
    const own = p.prices.filter(p.prices.some(sure) ? sure : p.prices.some(flat) ? flat : priced);
    return own.length ? Math.min(...own.map((c) => Number(c.amount))) : Number.MAX_VALUE;
  };
  const plans = company.plans.map((p) => ({
    ...p,
    prices: [
      ...p.prices.filter(sure),
      ...p.prices.filter((c) => flat(c) && !sure(c)),
      ...p.prices.filter((c) => !flat(c)),
    ],
  }));
  return { ...company, plans: plans.sort((a, b) => cost(a) - cost(b)) };
}

/** Which row each label of the price line goes in (0 and 2 above it, 1 and 3 below), left to right: the first
 * row where it does not touch the label before it. `at` and `width` are percentages of the line. */
export function labelRows(at: number[], width: number[]): number[] {
  const end = [0, 0, 0, 0].map(() => Number.NEGATIVE_INFINITY);
  return at.map((x, i) => {
    const free = end.findIndex((e) => e <= x - width[i] / 2);
    const row = free === -1 ? end.indexOf(Math.min(...end)) : free;
    end[row] = x + width[i] / 2;
    return row;
  });
}

const priced = (c: Claim) => c.amount !== null && c.amount !== undefined;
const isFree = (p: Plan) => p.prices.some((c) => priced(c) && Number(c.amount) === 0);
const isPaid = (p: Plan) => p.prices.some((c) => priced(c) && Number(c.amount) > 0);
/** Words for a price left to sales. Other words with no figure ("never priced per agent") are no price. */
const CUSTOM = /\b(?:contact|custom|sales|quote|talk to)\b/i;
/** A plan with a price that has no figure ("Contact sales", "Custom"). */
const isCustom = (p: Plan) =>
  !isFree(p) && !isPaid(p) && p.prices.some((c) => !priced(c) && CUSTOM.test(c.value_text));

/** The rows of "Plans side by side": the same place in each competitor's ladder, so like sits beside like. */
const LADDER: { name: string; pick: (c: Company) => Plan | undefined }[] = [
  { name: "Free plan", pick: (c) => c.plans.find(isFree) },
  { name: "Cheapest paid plan", pick: (c) => c.plans.filter(isPaid)[0] },
  {
    name: "Next plan",
    pick: (c) => (c.plans.filter(isPaid).length > 2 ? c.plans.filter(isPaid)[1] : undefined),
  },
  {
    name: "Top listed plan",
    pick: (c) => {
      const paid = c.plans.filter(isPaid);
      return paid.length > 1 ? paid[paid.length - 1] : undefined;
    },
  },
  { name: "Custom / contact sales", pick: (c) => c.plans.find(isCustom) },
];

/** A price in a cell: the figure and how it is billed, as one line of text (also what "Copy table" copies). */
const line = (c: Claim) => [figure(c), c.billing ? BILLED[c.billing] : null].filter(Boolean).join(" ");

/** The lowest paid figure as listed, in the currency most prices use: with no shared unit, the figure a
 * founder still asks for ("where do paid plans start?"). Not a ranking: its unit is said with it. */
function lowestListed(claims: Claim[]) {
  const paid = claims.filter(
    (c) => c.kind === "price" && c.label === "verified" && priced(c) && Number(c.amount) > 0,
  );
  const count = new Map<string, number>();
  for (const c of paid) count.set(c.currency ?? "", (count.get(c.currency ?? "") ?? 0) + 1);
  const main = [...count].sort((a, b) => b[1] - a[1])[0]?.[0];
  const low = paid
    .filter((c) => (c.currency ?? "") === main)
    .sort((a, b) => Number(a.amount) - Number(b.amount))[0];
  return { low, paid: paid.length };
}

/** At most one monthly and one yearly price per cell, so the table stays readable; the rest are counted. */
function few(prices: Claim[]): { shown: Claim[]; more: number } {
  const monthly = prices.find((c) => c.billing === "monthly");
  const yearly = prices.find((c) => c.billing === "annual");
  const shown =
    monthly || yearly ? [monthly, yearly].filter((c): c is Claim => Boolean(c)) : prices.slice(0, 2);
  return { shown, more: prices.length - shown.length };
}

/** The unit most competitors can be compared on, with its range: the headline figure. */
function headline(groups: UnitPriceGroup[], ranges: MarketRange[]) {
  const range = [...ranges].sort((a, b) => b.known - a.known).find((r) => r.low !== null && r.high !== null);
  const group = range ? groups.find((g) => g.unit === range.unit) : undefined;
  const known = (group?.prices ?? []).filter((p): p is UnitPrice & { low: string } => p.low !== null);
  const cheapest = [...known].sort((a, b) => Number(a.low) - Number(b.low))[0];
  return { range, known, cheapest };
}

/**
 * The finished page's summary for a founder (owner's request 2026-12-16, branch `founder-view`): three figures,
 * where each known unit price sits on one line, and every competitor's plans side by side, which can be copied
 * into a spreadsheet. It only restates checked facts and code-worked unit prices from the sections below; like
 * them, it describes the market and suggests no price.
 */
export function AtAGlance({
  claims,
  competitors = [],
  groups,
  loadSavedPage,
}: {
  claims: Claim[];
  competitors?: string[];
  /** The review's shared unit prices (`sharedUnits`). */
  groups: UnitPriceGroup[];
  loadSavedPage: (sourceId: number) => Promise<string>;
}) {
  const notPlans = new Set([...claims.filter(isAddOn), ...partsOf(claims)].map((c) => c.id));
  const plans = claims.filter((c) => !notPlans.has(c.id));
  const list = companies(plans, competitors).map(byPlanPrice);
  const shared = sharedUnits(planUnits(groups, notPlans));
  const { range, known, cheapest } = headline(shared.groups, shared.ranges);
  const listed = lowestListed(plans);
  const withFree = list.filter((c) => c.plans.some(isFree)).map((c) => c.name);
  const rows = LADDER.map((r) => ({ name: r.name, cells: list.map(r.pick) })).filter((r) =>
    r.cells.some(Boolean),
  );

  const [open, setOpen] = useState<Claim | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const close = useCallback(() => {
    setOpen(null);
    opener.current?.focus();
  }, []);
  const [copied, setCopied] = useState<string | null>(null);
  const copy = async () => {
    const head = ["", ...list.map((c) => c.name)].join("\t");
    const body = rows.map((r) =>
      [
        r.name,
        ...r.cells.map((p) => (p ? `${p.name}: ${few(p.prices).shown.map(line).join(" / ")}` : "–")),
      ].join("\t"),
    );
    try {
      await navigator.clipboard.writeText([head, ...body].join("\n"));
      setCopied("Copied. Paste it into a spreadsheet or a slide.");
    } catch {
      setCopied("Your browser did not allow copying. Select the table and copy it instead.");
    }
  };

  const colour = new Map(list.map((c, i) => [c.name, DOT_COLOURS[i % DOT_COLOURS.length]]));
  const lo = Math.min(...known.map((p) => Number(p.low)));
  const hi = Math.max(...known.map((p) => Number(p.low)));
  const span = hi - lo || 1;
  const at = (v: number) => 4 + ((v - lo) / span) * 92; // % along the line, with room for the end labels

  const onLine = [...known].sort((a, b) => Number(a.low) - Number(b.low));
  // About half a percent of the line per letter, at the width the results page gives it on a laptop.
  const labels = labelRows(
    onLine.map((p) => at(Number(p.low))),
    onLine.map((p) => `${p.plan} · ${money(p.currency, p.low)}`.length * 0.6 + 1),
  );

  return (
    <section
      id="at-a-glance"
      aria-label="At a glance"
      className="grid scroll-mt-36 grid-cols-1 gap-4 animate-drop-in"
    >
      <div className="grid gap-1">
        <h2 className="flex items-center gap-2.5 text-xl font-semibold tracking-tight text-ink-strong">
          <SectionNumber id="at-a-glance" />
          At a glance
        </h2>
        <p className="max-w-[70ch] text-xs text-muted-foreground">
          From the checked facts below. Scout shows the market; it does not suggest your price.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {range?.low && range.high ? (
          <Figure
            value={`${money(range.currency, range.low)} – ${money(range.currency, range.high)}`}
            label={`Price range per ${range.unit}, ${range.known} of ${range.total} competitors known`}
          />
        ) : (
          <Figure
            value={listed.low ? `From ${figure(listed.low)}` : "–"}
            label={
              listed.low
                ? `Lowest paid price listed: ${listed.low.company} ${listed.low.plan}, ${[listed.low.unit ? `per ${listed.low.unit}` : null, listed.low.billing ? BILLED[listed.low.billing] : null].filter(Boolean).join(", ")}. Competitors charge by different units, so prices are not ranked.`
                : "No paid price found"
            }
          />
        )}
        {cheapest ? (
          <Figure
            value={money(cheapest.currency, cheapest.low)}
            label={`Lowest per ${range?.unit}: ${cheapest.company}, ${cheapest.plan}`}
          />
        ) : (
          <Figure
            value={`${listed.paid}`}
            label={`paid prices found across ${list.length} competitors, each with its source`}
          />
        )}
        <Figure
          value={`${withFree.length} of ${list.length}`}
          label={withFree.length ? `offer a free plan: ${withFree.join(", ")}` : "offer a free plan"}
        />
      </div>

      {range && known.length > 1 ? (
        <figure className="grid gap-2 rounded-lg border border-border bg-card px-4 pt-3 pb-4">
          <figcaption className="text-[0.8125rem] font-medium text-ink-strong">
            Where each plan sits, per {range.unit}
          </figcaption>
          <div
            className="relative mx-2 h-24"
            role="img"
            aria-label={`Unit prices per ${range.unit} from lowest to highest`}
          >
            <div className="absolute top-1/2 right-0 left-0 h-1 -translate-y-1/2 rounded-full bg-muted" />
            {onLine.map((p, i) => (
              <div key={`${p.company}-${p.plan}-${p.low}`}>
                <div
                  className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2"
                  style={{ left: `${at(Number(p.low))}%` }}
                >
                  <Dot colour={colour.get(p.company)} />
                </div>
                <span
                  className="absolute -translate-x-1/2 whitespace-nowrap text-[0.6875rem] leading-4 text-muted-foreground"
                  style={{ left: `${at(Number(p.low))}%`, top: LABEL_TOP[labels[i]] }}
                >
                  {p.plan} · <span className="font-semibold text-ink-strong">{money(p.currency, p.low)}</span>
                </span>
              </div>
            ))}
          </div>
          <p className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
            {list
              .filter((c) => known.some((p) => p.company === c.name))
              .map((c) => (
                <span key={c.name} className="inline-flex items-center gap-1.5">
                  <span className="size-2.5 rounded-full" style={{ background: colour.get(c.name) }} />
                  {c.name}
                </span>
              ))}
          </p>
        </figure>
      ) : null}

      {rows.length ? (
        <div className="grid gap-2">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <h3 className="text-[0.9375rem] font-semibold text-ink-strong">Plans side by side</h3>
            <button
              type="button"
              onClick={copy}
              className="inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-md border border-border bg-card px-3 text-[0.8125rem] hover:bg-muted"
            >
              <Copy aria-hidden="true" className="size-3.5" />
              Copy table
            </button>
          </div>
          {copied ? <output className="text-xs text-muted-foreground">{copied}</output> : null}
          <div className="overflow-x-auto rounded-lg border border-border bg-card">
            <table className="w-full min-w-[36rem] border-collapse text-left text-[0.8125rem]">
              <thead>
                <tr className="bg-muted">
                  <td className="w-40 px-3 py-2.5" />
                  {list.map((c) => (
                    <th key={c.name} scope="col" className="px-3 py-2.5 font-semibold text-ink-strong">
                      {c.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.name} className="border-t border-border align-top">
                    <th scope="row" className="px-3 py-2.5 text-xs font-medium text-muted-foreground">
                      {r.name}
                    </th>
                    {r.cells.map((p, i) => (
                      <td key={list[i].name} className="px-3 py-2.5">
                        {p ? (
                          <div className="grid gap-0.5">
                            {/* "Free" over "Free" says it twice: the name shows only when it adds something. */}
                            {p.name && !(p.prices.length === 1 && figure(p.prices[0]) === p.name) ? (
                              <span className="text-xs text-muted-foreground">{p.name}</span>
                            ) : null}
                            {few(p.prices).shown.map((c) => (
                              <span key={c.id} className="flex flex-wrap items-baseline gap-x-1.5">
                                <span className="font-semibold tabular-nums text-ink-strong">
                                  {figure(c)}
                                </span>
                                {c.billing ? (
                                  <span className="text-[0.6875rem] text-muted-foreground">
                                    {BILLED[c.billing]}
                                  </span>
                                ) : null}
                                <button
                                  type="button"
                                  aria-label={`Citation ${c.citation}`}
                                  onClick={(e) => {
                                    opener.current = e.currentTarget;
                                    setOpen(c);
                                  }}
                                  className="cursor-pointer font-mono text-[0.6875rem] text-muted-foreground underline decoration-line-strong underline-offset-2 hover:text-foreground"
                                >
                                  {c.citation}
                                </button>
                              </span>
                            ))}
                            {few(p.prices).more ? (
                              <span className="text-[0.6875rem] text-muted-foreground">
                                +{few(p.prices).more} more in the list below
                              </span>
                            ) : null}
                          </div>
                        ) : (
                          <>
                            <span className="sr-only">none listed</span>
                            <span aria-hidden="true" className="text-sm font-bold text-ink-strong">
                              –
                            </span>
                          </>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-muted-foreground">
            Each plan's place in its own price list, cheapest first. Units can differ between competitors; the
            lists below say what each price is per, and list add-ons.
          </p>
        </div>
      ) : null}
      {open ? <CitationPanel claim={open} loadSavedPage={loadSavedPage} onClose={close} /> : null}
    </section>
  );
}

function Figure({ value, label }: { value: string; label: string }) {
  return (
    <div className="grid content-start gap-1 rounded-lg border border-border bg-card px-4 py-3">
      <span className="text-2xl font-bold tracking-tight tabular-nums text-ink-strong">{value}</span>
      <span className="text-xs text-muted-foreground">{label}</span>
    </div>
  );
}

function Dot({ colour }: { colour?: string }) {
  return (
    <span
      aria-hidden="true"
      className="mx-auto block size-4 rounded-full border-[3px] border-card shadow-[0_0_0_1px_var(--color-border)]"
      style={{ background: colour }}
    />
  );
}
