import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";
import type { MarketRange, ShownCurrency, UnitPrice, UnitPriceGroup } from "./api";

/** At most 2 decimals, as a price is read ("20.4326" → "20.43", "8.5" → "8.50", "19" → "19"). A figure
 * below 0.01 keeps 2 significant digits instead, so a per-token price never shows as 0.00. */
export function shown(value: string): string {
  const n = Number(value);
  if (!Number.isFinite(n)) return value;
  if (n !== 0 && Math.abs(n) < 0.01) return String(Number(n.toPrecision(2)));
  const r = Math.round(n * 100) / 100;
  return Number.isInteger(r) ? String(r) : r.toFixed(2);
}

/** A figure with its currency: a code goes after it ("0.22 MYR"), a symbol from the page before it
 * ("$0.05"). The value is what code worked out; it is only rounded for display here, marked "≈". */
export const money = (currency: string | null, value: string) => {
  const text = shown(value);
  // A rounded figure starts with "≈", so it is not read as the exact price on the page.
  const about = Number(text) !== Number(value) ? "≈ " : "";
  return currency && /^[A-Z]{3}$/.test(currency)
    ? `${about}${text} ${currency}`
    : `${about}${currency ?? ""}${text}`;
};
const priceText = (p: UnitPrice, value: string) => money(p.currency, value);

const amount = (p: UnitPrice) =>
  p.low === null || p.high === null
    ? null
    : p.low === p.high
      ? priceText(p, p.low)
      : `${priceText(p, p.low)} to ${priceText(p, p.high)}`;

/** Unit prices, one table per pricing unit. Each row shows how it was worked out and the citations it
 * came from. A unit price that could not be worked out says why. It describes the market only. */
export function UnitPrices({
  groups,
  ranges,
  inCurrency = null,
  currencies = [],
  onCurrency,
  extra,
  title = "Unit prices",
  intro = "What one unit costs on each plan, worked out by code from the claims in the evidence matrix. A unit price is compared only with others of the same pricing unit.",
}: {
  groups: UnitPriceGroup[];
  ranges: MarketRange[];
  inCurrency?: ShownCurrency | null;
  currencies?: string[];
  onCurrency?: (code: string | null) => void;
  /** A control for the header row, beside the currency: the review's detail switch. */
  extra?: ReactNode;
  /** The section's heading and the line under it. */
  title?: string;
  intro?: string;
}) {
  if (groups.length === 0) return null;
  const currency =
    onCurrency && currencies.length > 0 ? (
      <div className="grid justify-items-end gap-1">
        <CurrencySelect value={inCurrency?.code ?? null} currencies={currencies} onChange={onCurrency} />
        <RateLine inCurrency={inCurrency} />
      </div>
    ) : null;
  return (
    <section aria-label={title} className="grid grid-cols-1 gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid gap-1">
          <h2 className="text-base font-semibold text-ink-strong">{title}</h2>
          <p className="max-w-[70ch] text-xs text-muted-foreground">{intro}</p>
        </div>
        {extra || currency ? (
          <div className="flex flex-wrap items-start justify-end gap-3">
            {extra}
            {currency}
          </div>
        ) : null}
      </div>
      {groups.map((g) => (
        <div key={g.unit} className="grid grid-cols-1 gap-2">
          <h3 className="text-sm font-semibold text-ink-strong">
            {g.unit === "unit not stated" ? "Unit not stated" : `Per ${g.unit}`}
          </h3>
          <Range range={ranges.find((r) => r.unit === g.unit)} />
          {/* On a phone the working wraps inside the screen; wider, the table may scroll sideways. */}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm sm:min-w-[32rem]">
              <thead className="text-xs text-muted-foreground">
                <tr className="border-b border-border">
                  <th className="py-2 pr-3 font-medium">Competitor and plan</th>
                  <th className="py-2 pr-3 font-medium">Unit price</th>
                  <th className="py-2 font-medium">How it was worked out</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {g.prices.map((p) => (
                  <tr key={`${p.company}/${p.plan}/${p.claim_ids.join(",")}`} className="align-top">
                    <td className="py-2 pr-3">
                      <span className="font-medium text-ink-strong">{p.company}</span>
                      {p.plan ? <span className="text-muted-foreground"> · {p.plan}</span> : null}
                    </td>
                    <td className="py-2 pr-3 font-mono tabular-nums text-ink-strong">
                      {amount(p) ?? <span className="font-sans text-muted-foreground">Unknown</span>}
                    </td>
                    <td className="py-2 text-foreground [overflow-wrap:anywhere]">
                      {p.unknown ?? p.working}
                      {p.note ? <span className="block text-xs text-muted-foreground">{p.note}</span> : null}
                      {p.citations.map((c) => (
                        <span key={c} className="ml-1 font-mono text-xs tabular-nums text-muted-foreground">
                          [{c}]
                        </span>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </section>
  );
}

/** One dropdown for every unit price and range (prototype variant A, decided 2026-11-29). */
function CurrencySelect({
  value,
  currencies,
  onChange,
}: {
  value: string | null;
  currencies: string[];
  onChange: (code: string | null) => void;
}) {
  return (
    <label className="relative inline-flex items-center">
      <span className="sr-only">Show prices in</span>
      <select
        aria-label="Show prices in"
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value || null)}
        className="h-9 cursor-pointer appearance-none rounded-md border border-input bg-background pr-8 pl-3 text-[0.8125rem] text-ink-strong hover:border-line-strong focus-visible:border-brand focus-visible:outline-none"
      >
        <option value="">As on the pages</option>
        {currencies.map((c) => (
          <option key={c} value={c}>
            {c}
          </option>
        ))}
      </select>
      <ChevronDown
        aria-hidden="true"
        className="pointer-events-none absolute right-2.5 size-4 text-muted-foreground"
      />
    </label>
  );
}

/** Where the converted figures come from, under the dropdown: the source, the day and each rate used. */
function RateLine({ inCurrency }: { inCurrency: ShownCurrency | null }) {
  const line = "max-w-[48ch] text-right text-xs text-muted-foreground";
  if (!inCurrency) return <p className={line}>Prices as shown on the pages.</p>;
  // The rate service failed: a red warning right under the dropdown the founder just used.
  if (inCurrency.note)
    return (
      <p role="alert" className="max-w-[48ch] text-right text-xs text-destructive">
        {inCurrency.note}
      </p>
    );
  const used = Object.entries(inCurrency.rates);
  if (used.length === 0) return <p className={line}>Prices as shown on the pages ({inCurrency.code}).</p>;
  return (
    <p className={line}>
      Converted from {used.map(([code]) => code).join(", ")}. Rates from {inCurrency.source},{" "}
      <span className="font-mono">{inCurrency.date}</span>:{" "}
      <span className="font-mono">
        {used.map(([code, rate]) => `1 ${code} = ${rate} ${inCurrency.code}`).join("; ")}
      </span>
      . A reference rate, not a live quote.
    </p>
  );
}

/** The market price range of one pricing unit, next to its table. It describes the market only. */
function Range({ range }: { range: MarketRange | undefined }) {
  if (!range) return null;
  const span =
    range.low === null || range.high === null
      ? null
      : range.low === range.high
        ? money(range.currency, range.low)
        : `${money(range.currency, range.low)} to ${money(range.currency, range.high)}`;
  return (
    <section
      aria-label={`Market price range per ${range.unit}`}
      className="grid gap-1 rounded-md bg-muted px-3 py-2 text-sm"
    >
      <p>
        <span className="text-muted-foreground">Market price range: </span>
        {span ? (
          <span className="font-mono tabular-nums text-ink-strong">{span}</span>
        ) : (
          <span className="text-muted-foreground">no unit price known</span>
        )}
        <span className="text-muted-foreground">
          {" "}
          · known for {range.known} of {range.total}
        </span>
      </p>
      {range.unknown.length > 0 ? (
        <ul className="text-xs text-muted-foreground">
          {range.unknown.map((u) => (
            <li key={`${u.company}/${u.plan}`}>
              Not in the range:{" "}
              <span className="font-medium text-foreground">
                {u.company}
                {u.plan ? ` · ${u.plan}` : ""}
              </span>
              , {u.reason}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
