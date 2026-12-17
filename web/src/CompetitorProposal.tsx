// The competitor confirmation step (#11): an overlap map (how close each competitor is) beside a table of the
// tags each one shares with the founder's product. Replace opens under its own row; "More candidates" shows
// the stored candidates first and searches the web again only when none are left. Candidate links get a
// lightweight accessibility check; prices and claims are not extracted until the founder confirms the list.
import { Check, LoaderCircle, Lock, Plus, Repeat2, Search, X } from "lucide-react";
import { type FormEvent, useState } from "react";
import { SectionNumber } from "@/components/SectionBar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import {
  type CompetitorChoice,
  type Proposal,
  type ProposedCompetitor,
  plainError,
  type Tag,
  type TagKind,
} from "./api";

export const MAX_COMPETITORS = 3;
const KIND_NAMES: Record<TagKind, string> = {
  does: "what it does",
  customer: "customer type",
  pricing_unit: "pricing unit",
};
const KIND_HEADINGS: Record<TagKind, string> = {
  does: "What it does",
  customer: "Customer type",
  pricing_unit: "Pricing unit",
};
const KINDS: TagKind[] = ["does", "customer", "pricing_unit"];

interface Item extends CompetitorChoice {
  key: number;
  proposed?: ProposedCompetitor;
}

const describeTags = (tags: Tag[]) => tags.map((t) => `${KIND_NAMES[t.kind]}: ${t.value}`).join("; ");
const shared = (i: Item) => i.proposed?.overlap.length ?? 0;
// Runs saved before the knowledge base was removed can still hold other origins: those get no origin line.
const fromWeb = (i: Item) => i.proposed?.origin === "web search";

/* ------------------------------------------------------------------ the overlap map */

const C = 200;
/** The rings' outer edges, outermost first: 1 or 0 shared, 2 shared, 3 shared. The "You" disc has radius 26. */
const EDGES = [172, 124, 72];
/** Where a dot sits, by tags shared: in the middle of its ring's band (26-72, 72-124, 124-172), never on an
 * edge, so a 2-of-3 company cannot look like it is in the outer ring. */
const RING: Record<number, number> = { 3: 49, 2: 98, 1: 148, 0: 148 };

function place(items: Item[]) {
  const byRing = new Map<number, Item[]>();
  for (const i of items) {
    const r = RING[Math.min(3, shared(i))];
    byRing.set(r, [...(byRing.get(r) ?? []), i]);
  }
  const out: { item: Item; x: number; y: number }[] = [];
  for (const [r, ring] of byRing) {
    ring.forEach((item, n) => {
      // Spread over the ring, leaving a gap at the top for the ring's label; rings are staggered so names
      // on neighbouring rings do not line up.
      const gap = (40 * Math.PI) / 180;
      const span = 2 * Math.PI - 2 * gap;
      const stagger = r === RING[2] ? 0.45 : r === RING[3] ? 0.2 : 0;
      const a = -Math.PI / 2 + gap + (span * (n + 0.5)) / ring.length + stagger * (span / ring.length / 2);
      out.push({ item, x: C + r * Math.cos(a), y: C + r * Math.sin(a) });
    });
  }
  return out;
}

function OverlapMap({
  items,
  selected,
  onSelect,
}: {
  items: Item[];
  selected: number | null;
  onSelect: (key: number) => void;
}) {
  return (
    <figure className="grid gap-3">
      <div className="relative mx-auto aspect-square w-full max-w-[420px]">
        <svg viewBox="0 0 400 400" aria-hidden="true" className="absolute inset-0 size-full select-none">
          {EDGES.map((r, n) => (
            <circle
              key={r}
              cx={C}
              cy={C}
              r={r}
              fill={["oklch(0.985 0.006 262)", "oklch(0.965 0.014 262)", "oklch(0.935 0.028 262)"][n]}
              stroke="oklch(0.86 0.02 262)"
            />
          ))}
          {[
            { r: EDGES[0], text: "1 or 0 shared" },
            { r: EDGES[1], text: "2 shared" },
            { r: EDGES[2], text: "3 shared" },
          ].map(({ r, text }) => (
            <text
              key={r}
              x={C}
              y={C - r + 14}
              textAnchor="middle"
              className="fill-muted-foreground font-mono text-[9px] tracking-wide"
            >
              {text}
            </text>
          ))}
          <circle cx={C} cy={C} r={26} className="fill-brand" />
          <text
            x={C}
            y={C + 4}
            textAnchor="middle"
            className="fill-brand-foreground text-[11px] font-semibold"
          >
            You
          </text>
        </svg>
        {place(items).map(({ item, x, y }) => {
          const sel = selected === item.key;
          // Names sit outward, except near the left and right edges, where they turn inward to stay on screen.
          const left = Math.abs(x - C) > 110 ? x > C : x < C;
          return (
            <button
              key={item.key}
              type="button"
              aria-pressed={sel}
              aria-label={`${item.name}, ${shared(item)} of 3 tags shared${item.proposed ? "" : ", added by you"}`}
              onClick={() => onSelect(item.key)}
              className={cn(
                "absolute flex cursor-pointer items-center gap-1.5 rounded-full text-xs",
                left ? "flex-row-reverse translate-x-[10px]" : "-translate-x-[10px]",
                "-translate-y-1/2",
              )}
              style={
                left
                  ? { right: `${100 - (x / 400) * 100}%`, top: `${(y / 400) * 100}%` }
                  : { left: `${(x / 400) * 100}%`, top: `${(y / 400) * 100}%` }
              }
            >
              <span
                aria-hidden="true"
                className={cn(
                  "size-5 shrink-0 rounded-full border-2 transition-colors duration-200",
                  // Dashed only for a competitor the founder typed in; every proposed one is solid.
                  item.proposed ? "border-solid" : "border-dashed",
                  sel ? "border-brand bg-brand" : "border-ink-strong bg-background",
                )}
              />
              <span
                className={cn(
                  "rounded-sm bg-background/80 px-1 whitespace-nowrap",
                  sel ? "font-semibold text-brand-ink" : "text-foreground",
                )}
              >
                {item.name}
              </span>
            </button>
          );
        })}
      </div>
      <figcaption className="text-center text-xs text-muted-foreground">
        The closer to the centre, the more tags a competitor shares with your product.
      </figcaption>
    </figure>
  );
}

/* ------------------------------------------------------------------ one tag cell */

function TagCell({ item, kind }: { item: Item; kind: TagKind }) {
  const p = item.proposed;
  const own = p?.tags.find((t) => t.kind === kind) ?? p?.overlap.find((t) => t.kind === kind);
  if (!own)
    return (
      <span className="text-xs text-muted-foreground md:pt-0.5">
        <span className="md:hidden">{KIND_HEADINGS[kind]}: </span>
        <span aria-hidden="true" className="text-sm font-bold text-ink-strong">
          –
        </span>
        <span className="sr-only">not known</span>
      </span>
    );
  const hit = p?.overlap.some((t) => t.kind === kind && t.value === own.value) ?? false;
  return (
    <span className="md:pt-0.5">
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-sm border px-1.5 py-px text-left text-xs",
          hit
            ? "border-ink-strong bg-background font-semibold text-ink-strong"
            : "border-transparent bg-secondary text-muted-foreground",
        )}
      >
        {hit ? <Check aria-hidden="true" className="size-3" strokeWidth={2.5} /> : null}
        <span className="md:hidden">{KIND_HEADINGS[kind]}: </span>
        {own.value}
        {hit ? <span className="sr-only"> (shared with you)</span> : null}
      </span>
    </span>
  );
}

/* ------------------------------------------------------------------ more candidates */

interface More {
  /** The stored candidates shown so far. */
  shown: ProposedCompetitor[];
  /** Stored candidates not shown yet. */
  left: number;
  /** A web search for more can still run. */
  canSearch: boolean;
  expanding: boolean;
  /** The search ran and found nothing new. */
  noneFound: boolean;
  /** Why the last search failed, in plain words. */
  error: string | null;
  onMore: () => void;
}

/** The stored candidates shown so far, each with one action, and one "More candidates" button: it shows the
 * stored ones first and searches the web again only when none are left. With `swapFor` (the list is full), a
 * candidate's button first asks which listed competitor it goes in for. */
function MoreCandidates({
  shown,
  left,
  canSearch,
  expanding,
  noneFound,
  error,
  onMore,
  action,
  onPick,
  swapFor,
  onSwap,
}: More & {
  action: (c: ProposedCompetitor) => string;
  onPick: (c: ProposedCompetitor) => void;
  /** The listed competitors a candidate can swap in for. */
  swapFor?: Item[];
  onSwap?: (c: ProposedCompetitor, instead: Item) => void;
}) {
  const [swapping, setSwapping] = useState<ProposedCompetitor | null>(null);
  return (
    <div className="grid gap-2">
      {shown.length ? (
        <ul aria-label="More candidates" className="grid gap-1.5">
          {shown.map((candidate) => (
            <li
              key={`${candidate.pricing_url}:${candidate.name}`}
              className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 rounded-md bg-muted px-3 py-2"
            >
              <span className="grid min-w-0 gap-0.5">
                <span className="text-sm font-medium text-ink-strong">{candidate.name}</span>
                {candidate.what_it_does ? (
                  <span className="text-xs text-muted-foreground">{candidate.what_it_does}</span>
                ) : null}
              </span>
              {swapFor && swapping === candidate ? (
                <fieldset className="flex flex-wrap items-center gap-1.5">
                  <legend className="sr-only">Swap in {candidate.name} instead of</legend>
                  <span aria-hidden="true" className="text-xs text-muted-foreground">
                    Instead of
                  </span>
                  {swapFor.map((item) => (
                    <Button
                      key={item.key}
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setSwapping(null);
                        onSwap?.(candidate, item);
                      }}
                    >
                      {item.name}
                    </Button>
                  ))}
                  <Button type="button" variant="ghost" size="sm" onClick={() => setSwapping(null)}>
                    Cancel
                  </Button>
                </fieldset>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-label={`${action(candidate)}: ${candidate.name}`}
                  onClick={() => (swapFor ? setSwapping(candidate) : onPick(candidate))}
                >
                  {action(candidate)}
                </Button>
              )}
            </li>
          ))}
        </ul>
      ) : null}
      {left > 0 || canSearch ? (
        <Button
          type="button"
          variant="outline"
          className="justify-self-start"
          disabled={expanding}
          onClick={onMore}
        >
          {expanding ? (
            <LoaderCircle aria-hidden="true" className="animate-spin" />
          ) : (
            <Search aria-hidden="true" />
          )}
          {expanding ? "Searching…" : "More candidates"}
        </Button>
      ) : noneFound ? (
        <p className="text-xs text-muted-foreground">No more candidates found.</p>
      ) : null}
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}

/* ------------------------------------------------------------------ name and pricing page */

function OwnForm({
  replacing,
  onAdd,
  onCancel,
}: {
  /** The competitor this form replaces; null: it adds one. */
  replacing: Item | null;
  onAdd: (name: string, url: string) => void;
  onCancel?: () => void;
}) {
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const id = replacing ? `replace-${replacing.key}` : "competitor";
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return setProblem("Give the competitor's name.");
    if (!/^https?:\/\/\S+$/.test(url.trim()))
      return setProblem("Give its pricing page as a web address starting with https://.");
    onAdd(name.trim(), url.trim());
    setName("");
    setUrl("");
    setProblem(null);
  };
  return (
    <form
      onSubmit={submit}
      aria-label={replacing ? `Replace ${replacing.name} with your own` : "Add a competitor"}
      className={cn("grid gap-2", replacing ? "" : "rounded-lg border border-dashed border-line-strong p-3")}
    >
      <p className="text-xs font-medium text-muted-foreground">
        {replacing ? "Or your own" : "Add a competitor"}
      </p>
      <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto]">
        <label htmlFor={`${id}-name`} className="sr-only">
          Competitor name
        </label>
        <Input
          id={`${id}-name`}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Competitor name"
          className="h-9 bg-background"
        />
        <label htmlFor={`${id}-pricing`} className="sr-only">
          Pricing page
        </label>
        <Input
          id={`${id}-pricing`}
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://example.com/pricing"
          className="h-9 bg-background"
        />
        {replacing ? (
          <div className="flex flex-wrap gap-2">
            <Button type="submit" className="h-9">
              Put {name.trim() || "it"} in place of {replacing.name}
            </Button>
            <Button type="button" variant="ghost" className="h-9" onClick={onCancel}>
              Cancel
            </Button>
          </div>
        ) : (
          <Button type="submit" variant="outline" className="h-9">
            <Plus aria-hidden="true" />
            Add competitor
          </Button>
        )}
      </div>
      {problem ? (
        <p role="alert" className="text-xs text-destructive">
          {problem}
        </p>
      ) : null}
    </form>
  );
}

/* ------------------------------------------------------------------ the screen */

export interface CompetitorProposalProps {
  proposal: Proposal;
  /** A failure is shown under the Confirm button, and the list is kept. */
  onConfirm: (competitors: CompetitorChoice[]) => Promise<void> | void;
  /** A failure is shown under the "More candidates" button, which stays for a retry. */
  onSearchExpand: () => Promise<Proposal>;
  /** Set once the run is confirmed: the list the founder confirmed, shown read-only with its map (page 1 of a
   * finished run). The controls that change the list go, as the run has priced these. */
  confirmed?: CompetitorChoice[];
  /** When the founder confirmed them (ISO time), if known. */
  confirmedAt?: string | null;
}

/** The confirmed competitors as list items: each with its proposed candidate when there is one. */
function confirmedItems(proposal: Proposal, confirmed: CompetitorChoice[]): Item[] {
  const pool = [...proposal.competitors, ...(proposal.alternatives ?? [])];
  return confirmed.map((c, key) => {
    const proposed = pool.find(
      (p) => p.pricing_url === c.pricing_url || p.name.toLowerCase() === c.name.toLowerCase(),
    );
    return { key, name: c.name, pricing_url: c.pricing_url, proposed };
  });
}

const candidateKey = (candidate: ProposedCompetitor) =>
  candidate.website.toLowerCase() || candidate.pricing_url.toLowerCase() || candidate.name.toLowerCase();

export function CompetitorProposal({
  proposal,
  onConfirm,
  onSearchExpand,
  confirmed,
  confirmedAt,
}: CompetitorProposalProps) {
  const readOnly = confirmed !== undefined;
  const [items, setItems] = useState<Item[]>(() =>
    confirmed
      ? confirmedItems(proposal, confirmed)
      : proposal.competitors
          .slice(0, MAX_COMPETITORS)
          .map((c, key) => ({ key, name: c.name, pricing_url: c.pricing_url, proposed: c })),
  );
  const [alternatives, setAlternatives] = useState<ProposedCompetitor[]>(() => [
    ...proposal.competitors.slice(MAX_COMPETITORS),
    ...(proposal.alternatives ?? []),
  ]);
  const [visibleAlternatives, setVisibleAlternatives] = useState(0);
  const [nextKey, setNextKey] = useState(proposal.competitors.length + (proposal.alternatives?.length ?? 0));
  const [selected, setSelected] = useState<number | null>(items[0]?.key ?? null);
  const [replacing, setReplacing] = useState<number | null>(null);
  const [sending, setSending] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [expanding, setExpanding] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchFinished, setSearchFinished] = useState((proposal.search_expansion_count ?? 0) > 0);
  const [searchAdded, setSearchAdded] = useState(proposal.search_expansion_added ?? 0);
  const [blockedCandidates, setBlockedCandidates] = useState(proposal.blocked_candidates ?? []);

  const full = items.length >= MAX_COMPETITORS;
  const youHave = (k: TagKind) => proposal.product_tags.find((t) => t.kind === k)?.value;

  /** Puts `item` in the list: in place of `instead`, or at the end. */
  const put = (item: Item, instead: Item | null) => {
    setItems(instead ? items.map((i) => (i.key === instead.key ? item : i)) : [...items, item]);
    setNextKey(nextKey + 1);
    setSelected(item.key);
    setReplacing(null);
  };
  const addOwn = (instead: Item | null) => (name: string, pricing_url: string) =>
    put({ key: nextKey, name, pricing_url }, instead);
  const pick = (instead: Item | null) => (candidate: ProposedCompetitor) => {
    const rest = alternatives.filter((c) => c !== candidate);
    // A replaced proposal goes back among the candidates, shown, so it can be picked again.
    if (instead?.proposed) rest.push(instead.proposed);
    setAlternatives(rest);
    setVisibleAlternatives(Math.max(0, visibleAlternatives - 1) + (instead?.proposed ? 1 : 0));
    put(
      { key: nextKey, name: candidate.name, pricing_url: candidate.pricing_url, proposed: candidate },
      instead,
    );
  };

  const confirm = async () => {
    setSending(true);
    setConfirmError(null);
    try {
      await onConfirm(items.map(({ name, pricing_url }) => ({ name, pricing_url })));
    } catch (err) {
      setConfirmError(
        plainError(
          err,
          "Could not confirm the competitors: the server did not answer. Your list is kept, so you can try again.",
        ),
      );
    } finally {
      setSending(false);
    }
  };

  // Stored candidates first; a new web search only once none are left.
  const more = async () => {
    if (alternatives.length > visibleAlternatives) return setVisibleAlternatives(alternatives.length);
    setExpanding(true);
    setSearchError(null);
    try {
      const updated = await onSearchExpand();
      const incoming = [...updated.competitors.slice(MAX_COMPETITORS), ...(updated.alternatives ?? [])];
      const active = new Set(items.flatMap((item) => (item.proposed ? [candidateKey(item.proposed)] : [])));
      const merged = [...alternatives];
      const known = new Set(merged.map(candidateKey));
      for (const candidate of incoming) {
        const key = candidateKey(candidate);
        if (!active.has(key) && !known.has(key)) {
          known.add(key);
          merged.push(candidate);
        }
      }
      setAlternatives(merged);
      const blocked = [...blockedCandidates];
      const blockedKeys = new Set(blocked.map(candidateKey));
      for (const candidate of updated.blocked_candidates ?? []) {
        const key = candidateKey(candidate);
        if (!blockedKeys.has(key)) {
          blockedKeys.add(key);
          blocked.push(candidate);
        }
      }
      setBlockedCandidates(blocked);
      setVisibleAlternatives(merged.length);
      setSearchAdded(merged.length - alternatives.length);
      setSearchFinished(true);
    } catch (err) {
      // The button stays, for a safe retry.
      setSearchError(
        plainError(err, "Could not search for more candidates: the server did not answer. Try again."),
      );
    } finally {
      setExpanding(false);
    }
  };
  const moreProps: More = {
    shown: alternatives.slice(0, visibleAlternatives),
    left: alternatives.length - visibleAlternatives,
    canSearch: !searchFinished,
    expanding,
    noneFound: searchFinished && searchAdded === 0,
    error: searchError,
    onMore: more,
  };

  // A fixed last column (the Replace and Remove buttons), so the header, whose last cell is empty, lines up
  // with the rows: with `auto` it took no width in the header and the other columns came out wider.
  const cols = readOnly
    ? "md:grid-cols-[minmax(11rem,1.3fr)_repeat(3,minmax(0,1fr))]"
    : "md:grid-cols-[minmax(11rem,1.3fr)_repeat(3,minmax(0,1fr))_4.5rem]";

  if (proposal.outside_scope) {
    // Not an AI agent product: the agent covers only those, so it says so and offers no hunt (owner, 2026-12-08).
    return (
      <section aria-label="Competitor proposal" className="grid max-w-[64ch] gap-2">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Outside what I cover</h2>
        <p className="text-[0.8125rem] text-foreground">{proposal.note}</p>
        <a
          href="#/"
          className="justify-self-start text-[0.8125rem] font-medium text-brand-ink underline underline-offset-4 hover:text-brand"
        >
          Start a new run
        </a>
      </section>
    );
  }

  return (
    <section aria-label="Competitor proposal" className="grid gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="grid max-w-[64ch] gap-1">
          <h2 className="flex items-center gap-2.5 text-xl font-semibold tracking-tight text-ink-strong">
            {readOnly ? <SectionNumber n={2} /> : null}
            Who is closest to you
          </h2>
          <p className="text-[0.8125rem] text-muted-foreground">
            We searched the web, checked that these links answer, and ranked the candidates by how much they
            have in common with your product.
            {readOnly
              ? null
              : " The tags are our best guess, so give them a quick check. Nothing gets priced until you confirm."}
          </p>
          {readOnly ? (
            <p className="mt-1 flex items-center gap-1.5 text-[0.8125rem] text-muted-foreground">
              <Lock aria-hidden="true" className="size-3.5" />
              You confirmed these {items.length}
              {confirmedAt
                ? ` at ${new Date(confirmedAt).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`
                : ""}
              . To compare others, start a new run.
            </p>
          ) : null}
          {proposal.product_tags.length ? (
            <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[0.8125rem]">
              <span className="font-medium text-ink-strong">Your product:</span>
              {KINDS.map((k) => {
                const value = youHave(k);
                return value ? (
                  <span
                    key={k}
                    className="rounded-sm bg-brand-soft px-1.5 py-px text-xs font-semibold text-ink-strong"
                  >
                    <span className="sr-only">{KIND_NAMES[k]}: </span>
                    {value}
                  </span>
                ) : null;
              })}
              <span className="flex items-center gap-1 text-xs text-muted-foreground">
                <span className="inline-flex items-center rounded-sm border border-ink-strong px-1 text-ink-strong">
                  <Check aria-hidden="true" className="size-3" strokeWidth={2.5} />
                </span>
                <span aria-hidden="true">= same as yours</span>
                <span className="sr-only">A tick marks a tag that is the same as yours.</span>
              </span>
            </div>
          ) : null}
          {proposal.note ? <p className="text-[0.8125rem] text-foreground">{proposal.note}</p> : null}
        </div>
        {readOnly ? null : (
          <div className="grid justify-items-start gap-2 sm:justify-items-end">
            <Button
              type="button"
              size="lg"
              disabled={!items.length || items.length > MAX_COMPETITORS || sending}
              onClick={confirm}
              aria-describedby={confirmError ? "confirm-error" : undefined}
            >
              {sending ? (
                <LoaderCircle aria-hidden="true" className="animate-spin" />
              ) : (
                <Check aria-hidden="true" />
              )}
              Confirm competitors
            </Button>
            {confirmError ? (
              <p
                id="confirm-error"
                role="alert"
                className="max-w-[34ch] text-xs text-destructive sm:text-right"
              >
                {confirmError}
              </p>
            ) : null}
          </div>
        )}
      </div>

      {/* founder-view: the list a founder confirms comes first; the map, beside it, shows how close each is. */}
      {/* Read-only (page 1 of a finished run), the map leads, on the left and larger (owner, 2026-12-17). */}
      <div
        className={cn(
          "grid items-start gap-8 xl:gap-10",
          readOnly ? "lg:grid-cols-[340px_minmax(0,1fr)]" : "lg:grid-cols-[minmax(0,1fr)_300px]",
        )}
      >
        <div className={cn("grid gap-4", readOnly ? "lg:order-2" : "lg:order-1")}>
          {items.length ? (
            <div className="overflow-hidden rounded-lg border border-border bg-card">
              <div
                aria-hidden="true"
                className={cn(
                  "hidden gap-4 border-b border-border bg-muted px-4 py-2.5 text-xs text-muted-foreground md:grid",
                  cols,
                )}
              >
                <span className="font-medium">Competitor</span>
                {KINDS.map((k) => (
                  <span key={k} className="font-medium">
                    {KIND_HEADINGS[k]}
                  </span>
                ))}
                {readOnly ? null : <span />}
              </div>
              <ul aria-label="Competitors" className="divide-y divide-border">
                {items.map((item) => {
                  const sel = selected === item.key;
                  const open = replacing === item.key;
                  return (
                    <li
                      key={item.key}
                      aria-label={item.name}
                      className={cn(
                        "grid grid-cols-[1fr_auto] gap-x-4 gap-y-2 px-4 py-3 transition-colors md:items-start",
                        cols,
                        sel || open ? "bg-brand-soft" : "hover:bg-muted",
                      )}
                    >
                      <button
                        type="button"
                        onClick={() => setSelected(sel ? null : item.key)}
                        aria-pressed={sel}
                        className="grid cursor-pointer justify-items-start gap-0.5 text-left"
                      >
                        <span className="flex items-center gap-2 font-semibold text-ink-strong">
                          {item.name}
                          {item.proposed ? (
                            <span className="font-mono text-[11px] font-normal text-muted-foreground">
                              {shared(item)}/3
                            </span>
                          ) : null}
                        </span>
                        <span className="text-xs text-muted-foreground">
                          {item.proposed
                            ? item.proposed.what_it_does
                            : "Added by you. The agent reads its pricing page during the run."}
                        </span>
                        <span className="sr-only">
                          {fromWeb(item)
                            ? "Found by web search; its tags are the model's reading, not checked."
                            : item.proposed
                              ? ""
                              : "Added by you."}
                          {item.proposed?.overlap.length
                            ? ` Shares ${describeTags(item.proposed.overlap)}.`
                            : ""}
                        </span>
                      </button>
                      {item.proposed ? (
                        <div className="col-span-2 row-start-2 flex flex-wrap gap-1.5 md:contents">
                          {KINDS.map((k) => (
                            <TagCell key={k} item={item} kind={k} />
                          ))}
                        </div>
                      ) : (
                        <a
                          href={item.pricing_url}
                          target="_blank"
                          rel="noreferrer"
                          className="col-span-2 row-start-2 truncate text-xs md:col-span-3 md:row-start-auto md:pt-0.5"
                        >
                          {item.pricing_url}
                        </a>
                      )}
                      {readOnly ? null : (
                        <div className="col-start-2 row-start-1 flex items-start gap-1 md:col-start-auto md:row-start-auto">
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Replace ${item.name}`}
                            aria-expanded={open}
                            title={`Replace ${item.name}`}
                            onClick={() => setReplacing(open ? null : item.key)}
                          >
                            <Repeat2 aria-hidden="true" />
                          </Button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Remove ${item.name}`}
                            title={`Remove ${item.name}`}
                            onClick={() => {
                              setItems(items.filter((i) => i.key !== item.key));
                              if (open) setReplacing(null);
                              if (sel) setSelected(null);
                            }}
                          >
                            <X aria-hidden="true" />
                          </Button>
                        </div>
                      )}
                      {open ? (
                        // Under its own row: the candidates to use instead, or the founder's own.
                        <fieldset className="col-span-full grid min-w-0 gap-3 border-t border-border pt-3">
                          <legend className="sr-only">Replace {item.name}</legend>
                          <MoreCandidates
                            {...moreProps}
                            action={() => `Use instead of ${item.name}`}
                            onPick={pick(item)}
                          />
                          <OwnForm
                            replacing={item}
                            onAdd={addOwn(item)}
                            onCancel={() => setReplacing(null)}
                          />
                        </fieldset>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}

          {/* Its own box, also when the list is full; while a Replace panel is open, that panel holds them. */}
          {replacing !== null || readOnly ? null : (
            <section
              aria-labelledby="more-candidates"
              className="grid gap-3 rounded-lg border border-border p-4"
            >
              <div className="grid gap-0.5">
                <h3 id="more-candidates" className="text-sm font-semibold text-ink-strong">
                  More candidates
                </h3>
                <p className="text-xs text-muted-foreground">
                  {full
                    ? `${MAX_COMPETITORS} is the most per run, so a candidate you pick swaps in for one above.`
                    : "Add one to the list above, or search the web for more."}
                </p>
              </div>
              <MoreCandidates
                {...moreProps}
                action={() => (full ? "Swap in" : "Add")}
                onPick={pick(null)}
                swapFor={full ? items : undefined}
                onSwap={(candidate, instead) => pick(instead)(candidate)}
              />
              {full ? null : <OwnForm replacing={null} onAdd={addOwn(null)} />}
            </section>
          )}

          {blockedCandidates.length ? (
            <section aria-labelledby="blocked-candidates" className="grid gap-2 rounded-lg border p-4">
              <div className="grid gap-0.5">
                <h3 id="blocked-candidates" className="text-sm font-semibold text-ink-strong">
                  Links we could not check
                </h3>
                <p className="text-xs text-muted-foreground">
                  Sorry—we kept these candidates here for transparency, but did not put them in your
                  confirmable list.
                </p>
              </div>
              <ul className="grid gap-2">
                {blockedCandidates.map((candidate) => (
                  <li key={candidateKey(candidate)} className="grid gap-0.5 text-xs">
                    <a
                      href={candidate.pricing_url || candidate.website}
                      target="_blank"
                      rel="noreferrer"
                      className="w-fit font-medium text-brand-ink underline underline-offset-4"
                    >
                      {candidate.name}
                    </a>
                    <span className="text-muted-foreground">
                      Sorry, we could not check this link:{" "}
                      {candidate.access_reason || "the page did not answer"}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </div>
        <div className={cn("lg:sticky", readOnly ? "lg:top-40 lg:order-1" : "lg:top-24 lg:order-2")}>
          {items.length ? <OverlapMap items={items} selected={selected} onSelect={setSelected} /> : null}
        </div>
      </div>
    </section>
  );
}
