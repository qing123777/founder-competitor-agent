import type { MarketRange, UnitPriceGroup } from "./api";

const TIME = /^(month|monthly|mo|year|yearly|annual|annually|forever|lifetime|one-off|week)$/;

/** What a price is charged per, without the time it covers (billing says that): "per user per month",
 * "user/month" and "user" all read "user"; "month" and "forever" read nothing. */
export function unitOf(unit: string | null | undefined): string | null {
  if (!unit) return null;
  const parts = unit
    .toLowerCase()
    .replace(/^per\s+/, "")
    .split(/\s*\/\s*|\s+per\s+/)
    .map((p) => p.trim())
    .filter((p) => p && !TIME.test(p));
  return parts.length ? parts.join(" per ") : null;
}

/** The unit prices two or more competitors can be compared on. The server groups by the unit as written
 * ("user", "user per month"); this merges groups that mean the same unit, keeps those where two or more
 * competitors have a known price, and works out each one's range when the prices share a currency. A
 * plan left out of the range stays in the table with its reason, so the range lists none. */
export function sharedUnits(groups: UnitPriceGroup[]): { groups: UnitPriceGroup[]; ranges: MarketRange[] } {
  const merged = new Map<string, UnitPriceGroup>();
  for (const g of groups) {
    if (g.unit === "unit not stated") continue;
    const unit = unitOf(g.unit) ?? g.unit;
    const into = merged.get(unit) ?? { unit, prices: [] };
    into.prices.push(...g.prices);
    merged.set(unit, into);
  }
  const out: UnitPriceGroup[] = [];
  const ranges: MarketRange[] = [];
  for (const g of merged.values()) {
    const known = g.prices.filter((p) => p.low !== null && p.high !== null);
    const companies = new Set(known.map((p) => p.company));
    if (companies.size < 2) continue;
    out.push(g);
    const currencies = new Set(known.map((p) => p.currency));
    const lows = known.map((p) => Number(p.low));
    const highs = known.map((p) => Number(p.high));
    const one = currencies.size === 1;
    ranges.push({
      unit: g.unit,
      currency: one ? (known[0]?.currency ?? null) : null,
      low: one ? String(Math.min(...lows)) : null,
      high: one ? String(Math.max(...highs)) : null,
      known: companies.size,
      total: new Set(g.prices.map((p) => p.company)).size,
      unknown: [],
    });
  }
  return { groups: out, ranges };
}
