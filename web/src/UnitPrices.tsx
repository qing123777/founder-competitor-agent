import type { MarketRange, UnitPrice, UnitPriceGroup } from "./api";

const money = (currency: string | null, value: string) => `${currency ?? ""}${value}`;
const shown = (p: UnitPrice, value: string) => money(p.currency, value);

const amount = (p: UnitPrice) =>
  p.low === null || p.high === null
    ? null
    : p.low === p.high
      ? shown(p, p.low)
      : `${shown(p, p.low)} to ${shown(p, p.high)}`;

/** Unit prices, one table per pricing unit. Each row shows how it was worked out and the citations it
 * came from. A unit price that could not be worked out says why. It describes the market only. */
export function UnitPrices({ groups, ranges }: { groups: UnitPriceGroup[]; ranges: MarketRange[] }) {
  if (groups.length === 0) return null;
  return (
    <section aria-label="Unit prices" className="grid gap-4">
      <div className="grid gap-1">
        <h2 className="text-base font-semibold text-ink-strong">Unit prices</h2>
        <p className="text-xs text-muted-foreground">
          What one unit costs on each plan, worked out by code from the claims in the evidence matrix. A unit
          price is compared only with others of the same pricing unit.
        </p>
      </div>
      {groups.map((g) => (
        <div key={g.unit} className="grid gap-2">
          <h3 className="text-sm font-semibold text-ink-strong">
            {g.unit === "unit not stated" ? "Unit not stated" : `Per ${g.unit}`}
          </h3>
          <Range range={ranges.find((r) => r.unit === g.unit)} />
          <div className="overflow-x-auto">
            <table className="w-full min-w-[32rem] text-left text-sm">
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
                    <td className="py-2 text-foreground">
                      {p.unknown ?? p.working}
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
