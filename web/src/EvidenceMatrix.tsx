import { ChevronDown } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { CiteButton, LabelLegend, LabelTag, YOUR_CALL } from "@/components/LabelTag";
import { SectionNumber } from "@/components/SectionBar";
import { cn } from "@/lib/utils";
import { type Claim, getSavedPage } from "./api";
import { CitationPanel } from "./CitationPanel";
import { buildMatrix, type Entry, type Matrix, reasonOf } from "./evidence";
import { ROW_NAMES } from "./rows";

type Filter = "everything" | "attention";

/** Where the browser remembers the founder's filter. */
const FILTER_KEY = "evidence-filter";

function readFilter(): Filter {
  try {
    return localStorage.getItem(FILTER_KEY) === "attention" ? "attention" : "everything";
  } catch {
    return "everything"; // storage blocked: start with everything
  }
}

function writeFilter(filter: Filter) {
  try {
    localStorage.setItem(FILTER_KEY, filter);
  } catch {
    // storage blocked: the choice lasts for this page only
  }
}

/** Tailwind's md breakpoint: below it the matrix turns into one card per competitor. */
const WIDE = "(min-width: 48rem)";

function useWide(): boolean {
  const query = () => typeof window.matchMedia !== "function" || window.matchMedia(WIDE).matches;
  const [wide, setWide] = useState(query);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(WIDE);
    const change = () => setWide(media.matches);
    media.addEventListener("change", change);
    return () => media.removeEventListener("change", change);
  }, []);
  return wide;
}

/** Opens a claim's citation panel, remembering the button that opened it. */
type OnCite = (opener: HTMLButtonElement, claim: Claim) => void;

interface Props {
  runId: string;
  claims: Claim[];
  /** Loads a source's saved page; defaults to the API. The design preview passes stub text. */
  loadSavedPage?: (sourceId: number) => Promise<string>;
}

export function EvidenceMatrix({ runId, claims, loadSavedPage: load }: Props) {
  const [openId, setOpenId] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>(readFilter);
  const wide = useWide();
  const opener = useRef<HTMLButtonElement | null>(null);
  const open = claims.find((c) => c.id === openId);
  const loadSavedPage = useCallback(
    (sourceId: number) => (load ? load(sourceId) : getSavedPage(runId, sourceId)),
    [runId, load],
  );
  const close = useCallback(() => {
    setOpenId(null);
    opener.current?.focus();
  }, []);
  const onCite: OnCite = (button, claim) => {
    opener.current = button;
    setOpenId(claim.id);
  };
  const choose = (next: Filter) => {
    setFilter(next);
    writeFilter(next);
  };
  const filtered = filter === "attention";
  const matrix = buildMatrix(claims, filtered);
  const byId = new Map(claims.map((c) => [c.id, c]));
  const cell = { openId, onCite, byId, filtered };

  return (
    <>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <fieldset className="inline-flex rounded-md border border-border bg-card p-0.5">
          <legend className="sr-only">Show</legend>
          {(["everything", "attention"] as const).map((f) => (
            <button
              key={f}
              type="button"
              aria-pressed={filter === f}
              onClick={() => choose(f)}
              className={cn(
                "cursor-pointer rounded-[5px] px-3 py-1 text-[0.8125rem] transition-colors",
                filter === f
                  ? "bg-brand-soft font-medium text-brand-ink"
                  : "text-muted-foreground hover:bg-secondary hover:text-foreground",
              )}
            >
              {f === "everything" ? "Everything" : "Needs attention"}
            </button>
          ))}
        </fieldset>
        <p className="text-[0.8125rem] text-muted-foreground">
          {matrix.attention === 1 ? "1 fact needs attention" : `${matrix.attention} facts need attention`}
        </p>
      </div>
      {filtered && matrix.rows.length === 0 ? (
        <p className="rounded-lg border border-border bg-card px-4 py-6 text-sm text-muted-foreground">
          No fact needs attention.
        </p>
      ) : wide ? (
        <MatrixTable matrix={matrix} cell={cell} />
      ) : (
        <MatrixCards matrix={matrix} cell={cell} />
      )}
      <LabelLegend />
      {open ? <CitationPanel claim={open} loadSavedPage={loadSavedPage} onClose={close} /> : null}
    </>
  );
}

interface CellProps {
  openId: string | null;
  onCite: OnCite;
  byId: Map<string, Claim>;
  filtered: boolean;
}

/** Desktop: competitors across, rows down; the header row and the row names stay in view while it scrolls. */
function MatrixTable({ matrix, cell }: { matrix: Matrix; cell: CellProps }) {
  const { companies, rows } = matrix;
  const clear = clearCompanies(matrix, cell.filtered);
  return (
    <div className="max-h-[80dvh] overflow-auto rounded-lg border border-border bg-card">
      <table
        className="w-full table-fixed border-separate border-spacing-0 text-left"
        style={{ minWidth: `${9 + companies.length * 11}rem` }}
      >
        <thead>
          <tr>
            <td className="sticky top-0 left-0 z-[3] w-36 border-b border-border bg-muted px-4 py-3" />
            {companies.map((name) => (
              <th
                key={name}
                scope="col"
                className="sticky top-0 z-[2] border-b border-border bg-card px-4 py-3 text-sm font-semibold text-ink-strong"
              >
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={row.kind} className="[&:last-child>*]:border-b-0">
              <th
                scope="row"
                className="sticky left-0 z-[1] w-36 border-b border-border bg-muted px-4 py-4 align-top font-normal"
              >
                <span className="block text-xs font-medium text-muted-foreground">{ROW_NAMES[row.kind]}</span>
                {/* The count is about every fact, so it hides while the filter shows only some. */}
                {cell.filtered ? null : <FoundCount found={row.found} of={companies.length} />}
              </th>
              {companies.map((company) => (
                <td key={company} className="border-b border-border px-4 py-4 align-top">
                  {/* Said once, at the top of the column, so a column left empty by the filter is not read as broken. */}
                  {clear.has(company) ? (
                    i === 0 ? (
                      <NothingNeedsAttention />
                    ) : null
                  ) : (
                    <Cell entries={row.cells.get(company) ?? []} {...cell} />
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** While filtered, the competitors with no fact that needs attention. */
function clearCompanies(matrix: Matrix, filtered: boolean): Set<string> {
  if (!filtered) return new Set();
  return new Set(
    matrix.companies.filter((company) =>
      matrix.rows.every((row) => (row.cells.get(company) ?? []).length === 0),
    ),
  );
}

function NothingNeedsAttention() {
  return <p className="text-sm text-muted-foreground">Nothing needs attention</p>;
}

/** Phone: one card per competitor, listing its rows. */
function MatrixCards({ matrix, cell }: { matrix: Matrix; cell: CellProps }) {
  const cards = matrix.companies.map((company) => ({
    company,
    rows: matrix.rows.filter((row) => !cell.filtered || (row.cells.get(company) ?? []).length > 0),
  }));
  return (
    <div className="grid gap-3">
      {cards.map(({ company, rows }) => (
        <CompanyCard key={company} company={company} rows={rows} cell={cell} />
      ))}
    </div>
  );
}

function CompanyCard({ company, rows, cell }: { company: string; rows: Matrix["rows"]; cell: CellProps }) {
  const id = useId();
  const found = rows.filter((row) => (row.cells.get(company) ?? []).length > 0).length;
  return (
    <article aria-labelledby={id} className="rounded-lg border border-border bg-card">
      <div className="flex items-baseline justify-between gap-3 border-b border-border px-4 py-3">
        <h3 id={id} className="text-sm font-semibold text-ink-strong">
          {company}
        </h3>
        {cell.filtered ? null : <FoundCount found={found} of={rows.length} />}
      </div>
      {rows.length === 0 ? (
        <div className="px-4 py-3">
          <NothingNeedsAttention />
        </div>
      ) : null}
      <dl className="divide-y divide-border">
        {rows.map((row) => {
          const entries = row.cells.get(company) ?? [];
          return (
            // A row with nothing found takes one short line: its name and the dash side by side.
            <div
              key={row.kind}
              className={cn(
                "px-4",
                entries.length === 0 ? "flex items-baseline gap-3 py-2" : "grid gap-2 py-3",
              )}
            >
              <dt className="text-xs font-medium text-muted-foreground">{ROW_NAMES[row.kind]}</dt>
              <dd>
                <Cell entries={entries} {...cell} />
              </dd>
            </div>
          );
        })}
      </dl>
    </article>
  );
}

/** "3 of 4 found": in a row header, competitors with a fact in that row; on a phone card, that competitor's
 * rows with a fact. */
function FoundCount({ found, of }: { found: number; of: number }) {
  return (
    <span className="mt-1 block font-mono text-[0.6875rem] text-muted-foreground tabular-nums">
      {found} of {of} found
    </span>
  );
}

function Cell({ entries, filtered, ...rest }: CellProps & { entries: Entry[] }) {
  if (entries.length === 0) {
    // While filtered, an empty cell only means nothing there needs attention.
    if (filtered) return null;
    return (
      <>
        <span className="sr-only">Not found</span>
        <span aria-hidden="true" className="text-sm font-bold text-ink-strong">
          —
        </span>
      </>
    );
  }
  const groups = byPlan(entries);
  if (groups.length === 1 && !groups[0].plan) {
    return (
      <div className="grid gap-3">
        {entries.map((entry) => (
          <EntryView key={entry.claim.id} entry={entry} {...rest} />
        ))}
      </div>
    );
  }
  // One block per plan, cheapest first as in "What your competitors charge", its monthly price above its yearly
  // one, so a competitor's prices can be read plan by plan (2026-12-16, prototype "by plan").
  return (
    <div className="grid divide-y divide-border">
      {groups.map((g) => (
        <div key={g.plan} className="grid gap-2 py-3 first:pt-0 last:pb-0">
          {g.plan ? <span className="text-xs font-medium text-ink-strong">{g.plan}</span> : null}
          {g.entries.map((entry) => (
            <EntryView key={entry.claim.id} entry={entry} inPlan {...rest} />
          ))}
        </div>
      ))}
    </div>
  );
}

const BILLING_ORDER: Record<string, number> = { monthly: 0, annual: 1, "one-off": 2 };
const amountOf = (c: Claim) =>
  c.amount === null || c.amount === undefined ? Number.POSITIVE_INFINITY : Number(c.amount);

/** A cell's entries by plan: plans from cheapest, and in each a current price before an outdated one, then
 * monthly before yearly. Entries with no plan come last, as one group with no name. */
export function byPlan(entries: Entry[]): { plan: string; entries: Entry[] }[] {
  const groups = new Map<string, Entry[]>();
  for (const e of entries) {
    const plan = e.claim.plan ?? "";
    groups.set(plan, [...(groups.get(plan) ?? []), e]);
  }
  const cheapest = (list: Entry[]) => Math.min(...list.map((e) => amountOf(e.claim)));
  const rank = (e: Entry) =>
    Number(e.claim.label === "outdated") * 10 + (BILLING_ORDER[e.claim.billing ?? ""] ?? 3);
  return [...groups]
    .map(([plan, list]) => ({ plan, entries: [...list].sort((a, b) => rank(a) - rank(b)) }))
    .sort((a, b) => Number(!a.plan) - Number(!b.plan) || cheapest(a.entries) - cheapest(b.entries));
}

/** A value, its citation and its label. What explains the label (the reason, the founder's pick, the values it
 * replaced, what replaced it) sits behind the label, which opens it below. */
function EntryView({
  entry,
  inPlan = false,
  openId,
  onCite,
  byId,
}: Omit<CellProps, "filtered"> & { entry: Entry; inPlan?: boolean }) {
  const [shown, setShown] = useState(false);
  const detailsId = useId();
  const c = entry.claim;
  const reason = reasonOf(c);
  const yourCall = c.label === "conflicting" && Boolean(c.founder_dismissed);
  const pick = yourCall
    ? "Your call on its review card: not a real conflict; not verified by the agent"
    : c.label === "conflicting" && c.founder_pick != null
      ? c.founder_pick === c.source.id
        ? "Your pick on its review card; not verified by the agent"
        : "Not your pick on its review card"
      : null;
  const newer = c.label === "outdated" && c.replaced_by ? byId.get(c.replaced_by) : undefined;
  const hasDetails = Boolean(reason || pick || newer || entry.older.length > 0);

  return (
    <div className="grid justify-items-start gap-1.5 animate-drop-in">
      <Value claim={c} inPlan={inPlan} openId={openId} onCite={onCite} />
      {hasDetails ? (
        <button
          type="button"
          // Starts with the label's visible name, so voice control finds it by what it shows.
          aria-label={`${yourCall ? YOUR_CALL : (c.label ?? "checking")}, show details`}
          aria-expanded={shown}
          aria-controls={shown ? detailsId : undefined}
          onClick={() => setShown((s) => !s)}
          className="group inline-flex cursor-pointer items-center gap-1 rounded-sm"
        >
          <LabelTag label={c.label} dismissed={c.founder_dismissed} />
          <ChevronDown
            aria-hidden="true"
            className="size-3.5 text-muted-foreground transition-transform group-hover:text-foreground group-aria-expanded:rotate-180"
          />
        </button>
      ) : (
        <LabelTag label={c.label} dismissed={c.founder_dismissed} />
      )}
      {hasDetails && shown ? (
        <div
          id={detailsId}
          className="grid max-w-[34ch] gap-2 border-l-2 border-line-strong pl-2.5 text-xs text-muted-foreground"
        >
          {pick ? <p className="font-medium text-ink-strong">{pick}</p> : null}
          {reason ? <p>{reason}</p> : null}
          {entry.older.map((o) => (
            <div key={o.id} className="grid justify-items-start gap-1">
              <span>Earlier value</span>
              <Value claim={o} openId={openId} onCite={onCite} />
              <LabelTag label={o.label} />
              {reasonOf(o) ? <p>{reasonOf(o)}</p> : null}
            </div>
          ))}
          {newer ? (
            <p>
              Replaced by
              <CiteButton
                n={newer.citation}
                label={`Replaced by citation ${newer.citation}`}
                onOpen={(button) => onCite(button, newer)}
              />
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

const BILLING_TAG: Record<string, string> = { monthly: "monthly", annual: "yearly", "one-off": "one-off" };

/** The value as the page words it. Under its plan's name (`inPlan`) it does not repeat the plan, and says how
 * it is billed, which the page's words often leave out. */
function Value({
  claim: c,
  inPlan = false,
  openId,
  onCite,
}: {
  claim: Claim;
  inPlan?: boolean;
  openId: string | null;
  onCite: OnCite;
}) {
  const billing = inPlan && c.billing ? BILLING_TAG[c.billing] : undefined;
  return (
    <div>
      {c.plan && !inPlan ? <span className="text-xs text-muted-foreground">{c.plan}: </span> : null}
      <span
        className={cn(
          "value font-semibold text-ink-strong",
          c.label === "outdated" && "font-normal text-muted-foreground line-through decoration-1",
        )}
      >
        {c.value_text}
      </span>
      {billing ? (
        <span className="ml-1.5 rounded-full border border-border bg-muted px-1.5 text-[0.6875rem] text-muted-foreground">
          {billing}
        </span>
      ) : null}
      <CiteButton n={c.citation} open={openId === c.id} onOpen={(button) => onCite(button, c)} />
    </div>
  );
}

/** The evidence matrix under its heading, as the run page and the review show it. */
export function EvidenceSection(props: Props) {
  return (
    // The id lets the run page's "See the evidence" button scroll here.
    <section
      id="evidence-matrix"
      aria-label="Evidence matrix"
      className="grid scroll-mt-36 grid-cols-1 gap-3"
    >
      <h2 className="flex items-center gap-2.5 text-xl font-semibold tracking-tight text-ink-strong">
        <SectionNumber id="evidence-matrix" />
        Evidence matrix
      </h2>
      <EvidenceMatrix {...props} />
    </section>
  );
}
