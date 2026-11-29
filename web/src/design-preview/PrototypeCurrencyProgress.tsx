// PROTOTYPE (throwaway, never merge). Two questions on one branch:
// ?currency=A|B on #/design-preview/review: how unit prices and ranges switch currency (ticket #26).
// ?progress=A|B on #/design-preview/competitors: what the founder sees while the main agent proposes.
// All numbers and rates are made up.
import { Check, ChevronDown, Loader } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { cn } from "@/lib/utils";

type Variant = "A" | "B";

export function param(name: "currency" | "progress"): Variant | null {
  const v = new URLSearchParams(window.location.search).get(name);
  return v === "A" || v === "B" ? v : null;
}

// ---------- 1. Currency ----------

const RATES: Record<string, number> = { USD: 1, EUR: 0.92, MYR: 4.41, GBP: 0.79, SGD: 1.34 };
const CURRENCIES = Object.keys(RATES);

function money(usd: number, currency: string): string {
  const v = usd * RATES[currency];
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    minimumFractionDigits: v < 1 ? 3 : 0,
    maximumFractionDigits: v < 1 ? 3 : 2,
  }).format(v);
}

interface Row {
  company: string;
  plan: string;
  usd: number | null;
  working: string;
}
interface Group {
  unit: string;
  of: number;
  rows: Row[];
}

const GROUPS: Group[] = [
  {
    unit: "conversation",
    of: 3,
    rows: [
      { company: "BoldDesk", plan: "Scale AI", usd: 0.0495, working: "$99 / month ÷ 2,000 conversations" },
      { company: "Tidio", plan: "Growth", usd: 0.1, working: "$0.10 each, pay as you go" },
      { company: "Intercom Fin", plan: "Pro", usd: null, working: "unknown · annual price only" },
    ],
  },
  {
    unit: "seat",
    of: 2,
    rows: [
      { company: "BoldDesk", plan: "Help Desk", usd: 30, working: "$30 per agent / month" },
      { company: "Tidio", plan: "Plus", usd: 35, working: "$35 per seat / month" },
    ],
  },
];

function known(g: Group) {
  return g.rows.filter((r) => r.usd !== null) as (Row & { usd: number })[];
}

function Select({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  return (
    <label className="relative inline-flex items-center">
      <span className="sr-only">{label}</span>
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 cursor-pointer appearance-none rounded-md border border-input bg-background pr-8 pl-3 font-mono text-[0.8125rem] text-ink-strong hover:border-line-strong focus-visible:border-brand focus-visible:outline-none"
      >
        {CURRENCIES.map((c) => (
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

function Section({ action, children }: { action?: ReactNode; children: ReactNode }) {
  return (
    <section aria-labelledby="unit-heading" className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid gap-1">
          <h2 id="unit-heading" className="text-base font-semibold text-ink-strong">
            Unit prices
          </h2>
          <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
            What one unit costs on each plan, compared only with plans that charge by the same unit. It
            describes the market; it is not a price for you.
          </p>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function CurrencyPrototype({ variant }: { variant: Variant }) {
  const [currency, setCurrency] = useState(variant === "A" ? "MYR" : "MYR");
  const rate = `1 USD = ${RATES[currency]} ${currency}`;

  if (variant === "A") {
    return (
      <Section
        action={
          <div className="grid justify-items-end gap-1">
            <Select value={currency} onChange={setCurrency} label="Show prices in" />
          </div>
        }
      >
        {GROUPS.map((g) => {
          const k = known(g);
          const lo = Math.min(...k.map((r) => r.usd));
          const hi = Math.max(...k.map((r) => r.usd));
          return (
            <div key={g.unit} className="grid gap-3 rounded-lg border border-border bg-background p-4">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <h3 className="font-semibold text-ink-strong">Per {g.unit}</h3>
                <span className="font-mono text-lg font-semibold tabular-nums text-ink-strong">
                  {money(lo, currency)} – {money(hi, currency)}
                </span>
                <span className="text-xs text-muted-foreground">
                  known for {k.length} of {g.of}
                </span>
              </div>
              <ul className="grid divide-y divide-border border-t border-border">
                {g.rows.map((r) => (
                  <li
                    key={r.company + r.plan}
                    className="grid grid-cols-[1fr_auto] gap-3 py-2 text-[0.8125rem]"
                  >
                    <span>
                      <span className="font-medium text-ink-strong">{r.company}</span>{" "}
                      <span className="text-muted-foreground">
                        {r.plan} · {r.working}
                      </span>
                    </span>
                    <span className="font-mono tabular-nums text-ink-strong">
                      {r.usd === null ? "unknown" : money(r.usd, currency)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
        <p className="font-mono text-xs text-muted-foreground">
          {currency === "USD"
            ? "Prices as shown on the pages (USD)."
            : `Converted from USD. Rates from Frankfurter, 2026-11-29: ${rate}.`}
        </p>
      </Section>
    );
  }

  return (
    <Section>
      {GROUPS.map((g, gi) => {
        const k = known(g);
        const lo = Math.min(...k.map((r) => r.usd));
        const hi = Math.max(...k.map((r) => r.usd));
        return (
          <div key={g.unit} className="grid gap-3 rounded-lg border border-border bg-background p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="grid gap-0.5">
                <h3 className="font-semibold text-ink-strong">Per {g.unit}</h3>
                <span className="font-mono text-lg font-semibold tabular-nums text-ink-strong">
                  {money(lo, "USD")} – {money(hi, "USD")}
                </span>
                {currency !== "USD" ? (
                  <span className="font-mono text-xs tabular-nums text-muted-foreground">
                    ≈ {money(lo, currency)} – {money(hi, currency)}
                  </span>
                ) : null}
                <span className="text-xs text-muted-foreground">
                  known for {k.length} of {g.of}
                </span>
              </div>
              {gi === 0 ? (
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  Also show in
                  <Select value={currency} onChange={setCurrency} label="Also show in" />
                </div>
              ) : null}
            </div>
            <ul className="grid divide-y divide-border border-t border-border">
              {g.rows.map((r) => (
                <li
                  key={r.company + r.plan}
                  className="grid grid-cols-[1fr_auto] gap-3 py-2 text-[0.8125rem]"
                >
                  <span>
                    <span className="font-medium text-ink-strong">{r.company}</span>{" "}
                    <span className="text-muted-foreground">
                      {r.plan} · {r.working}
                    </span>
                  </span>
                  <span className="grid justify-items-end font-mono tabular-nums">
                    <span className="text-ink-strong">
                      {r.usd === null ? "unknown" : money(r.usd, "USD")}
                    </span>
                    {r.usd !== null && currency !== "USD" ? (
                      <span
                        className="text-xs text-muted-foreground"
                        title={`Frankfurter, 2026-11-29: ${rate}`}
                      >
                        ≈ {money(r.usd, currency)}
                      </span>
                    ) : null}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
      {currency !== "USD" ? (
        <p className="font-mono text-xs text-muted-foreground">
          ≈ values: Frankfurter reference rate, 2026-11-29 ({rate}).
        </p>
      ) : null}
    </Section>
  );
}

// ---------- 2. Live progress while proposing ----------

const STEPS = [
  { t: 0, text: "Reading your product description" },
  { t: 3, text: "Searching the company directory: support agent" },
  { t: 7, text: "Searching the company directory: chat and email" },
  { t: 11, text: "Searching the web: AI support agent pricing" },
  { t: 18, text: "Opening bolddesk.com/pricing" },
  { t: 24, text: "Opening tidio.com/pricing" },
  { t: 30, text: "Ranking competitors by the tags they share with you" },
];
const END = 36;

function useClock() {
  const [t, setT] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setT((x) => (x >= END ? x : x + 1)), 1000);
    return () => clearInterval(id);
  }, []);
  return t;
}

const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

export function ProgressPrototype({ variant }: { variant: Variant }) {
  const t = useClock();
  const done = STEPS.filter((s) => s.t <= t);
  const current = done[done.length - 1];

  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Who is closest to you</h2>
        <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
          The agent looks in the company directory and on the web. No price search starts until you confirm
          the list.
        </p>
      </div>

      {variant === "A" ? (
        <output
          aria-live="polite"
          className="flex max-w-2xl items-center gap-3 rounded-lg border border-border bg-background px-4 py-3"
        >
          <Loader aria-hidden="true" className="size-4 shrink-0 animate-spin text-brand" />
          <span key={current.text} className="flex-1 animate-drop-in text-[0.9375rem] text-ink-strong">
            {current.text}
          </span>
          <span className="font-mono text-xs tabular-nums text-muted-foreground">{clock(t)}</span>
        </output>
      ) : (
        <section aria-label="What the agent is doing" className="grid max-w-2xl gap-3">
          <div className="flex items-center justify-between">
            <span className="text-[0.8125rem] font-medium text-ink-strong">Finding competitors</span>
            <span className="font-mono text-xs tabular-nums text-muted-foreground">{clock(t)}</span>
          </div>
          <ol className="grid gap-2 border-l border-border pl-4">
            {done.map((s, i) => {
              const now = i === done.length - 1 && t < END;
              return (
                <li key={s.text} className="flex animate-drop-in items-center gap-2.5 text-[0.875rem]">
                  {now ? (
                    <Loader aria-hidden="true" className="size-4 shrink-0 animate-spin text-brand" />
                  ) : (
                    <Check aria-hidden="true" className="size-4 shrink-0 text-ink-strong" />
                  )}
                  <span className={cn(now ? "text-ink-strong" : "text-muted-foreground")}>{s.text}</span>
                  <span className="ml-auto font-mono text-[0.6875rem] tabular-nums text-muted-foreground">
                    {clock(s.t)}
                  </span>
                </li>
              );
            })}
          </ol>
        </section>
      )}
    </div>
  );
}

// ---------- Switcher ----------

export function Switcher({ name, current }: { name: "currency" | "progress"; current: Variant }) {
  const labels = {
    currency: { A: "One dropdown converts everything", B: "Original first, converted beneath" },
    progress: { A: "One changing status line", B: "Growing step list" },
  }[name];
  const go = () => {
    const url = new URL(window.location.href);
    url.searchParams.set(name, current === "A" ? "B" : "A");
    window.location.href = url.toString();
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLSelectElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") go();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return (
    <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-3 rounded-full bg-black px-4 py-2 font-mono text-xs text-white shadow-lg">
      <button type="button" onClick={go}>
        ←
      </button>
      <span>
        {current} ({labels[current]})
      </span>
      <button type="button" onClick={go}>
        →
      </button>
    </div>
  );
}
