// The competitor confirmation step (#11): an overlap map (how close each competitor is) beside a table of the
// tags each one shares with the founder's product. Optional candidate expansion can search again here, but
// pricing pages and claims are not researched until the founder confirms the list.
import { Check, Globe, LoaderCircle, Plus, Repeat2, Search, X } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { CompetitorChoice, Proposal, ProposedCompetitor, Tag, TagKind } from "./api";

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

const ORIGIN_TEXT: Record<string, string> = {
  "knowledge base": "From the company directory",
  "web search": "Found by web search, not in the company directory",
};

interface Item extends CompetitorChoice {
  key: number;
  proposed?: ProposedCompetitor;
}

const describeTags = (tags: Tag[]) => tags.map((t) => `${KIND_NAMES[t.kind]}: ${t.value}`).join("; ");
const shared = (i: Item) => i.proposed?.overlap.length ?? 0;
const isWeb = (i: Item) => !i.proposed || i.proposed.origin === "web search";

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
          const web = isWeb(item);
          // Names sit outward, except near the left and right edges, where they turn inward to stay on screen.
          const left = Math.abs(x - C) > 110 ? x > C : x < C;
          return (
            <button
              key={item.key}
              type="button"
              aria-pressed={sel}
              aria-label={`${item.name}, ${shared(item)} of 3 tags shared${web ? ", found by web search only" : ""}`}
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
                  web && "border-dashed",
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
      <figcaption className="grid justify-items-center gap-1 text-center text-xs text-muted-foreground">
        <span>The closer to the centre, the more tags a competitor shares with your product.</span>
        <span className="flex flex-wrap justify-center gap-x-5 gap-y-1">
          <span className="flex items-center gap-1.5">
            <svg aria-hidden="true" viewBox="0 0 14 14" className="size-3.5">
              <circle cx="7" cy="7" r="5.5" className="fill-background stroke-ink-strong" strokeWidth="1.5" />
            </svg>
            In the company directory
          </span>
          <span className="flex items-center gap-1.5">
            <svg aria-hidden="true" viewBox="0 0 14 14" className="size-3.5">
              <circle
                cx="7"
                cy="7"
                r="5.5"
                className="fill-background stroke-ink-strong"
                strokeWidth="1.5"
                strokeDasharray="2.5 2"
              />
            </svg>
            Web search or added by you
          </span>
        </span>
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
        <span className="md:hidden">{KIND_HEADINGS[kind]}: </span>not known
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

/* ------------------------------------------------------------------ the screen */

export interface CompetitorProposalProps {
  proposal: Proposal;
  onConfirm: (competitors: CompetitorChoice[]) => Promise<void> | void;
  onSearchExpand: () => Promise<Proposal>;
}

const candidateKey = (candidate: ProposedCompetitor) =>
  candidate.kb_id ||
  candidate.website.toLowerCase() ||
  candidate.pricing_url.toLowerCase() ||
  candidate.name.toLowerCase();

export function CompetitorProposal({ proposal, onConfirm, onSearchExpand }: CompetitorProposalProps) {
  const [items, setItems] = useState<Item[]>(() =>
    proposal.competitors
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
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [expanding, setExpanding] = useState(false);
  const [searchFinished, setSearchFinished] = useState((proposal.search_expansion_count ?? 0) > 0);
  const [searchAdded, setSearchAdded] = useState(proposal.search_expansion_added ?? 0);

  const replaced = items.find((i) => i.key === replacing);
  const full = items.length >= MAX_COMPETITORS && !replaced;
  const selectedItem = items.find((i) => i.key === selected);
  const youHave = (k: TagKind) => proposal.product_tags.find((t) => t.kind === k)?.value;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return setProblem("Give the competitor's name.");
    if (!/^https?:\/\/\S+$/.test(url.trim()))
      return setProblem("Give its pricing page as a web address starting with https://.");
    const item: Item = { key: nextKey, name: name.trim(), pricing_url: url.trim() };
    setNextKey(nextKey + 1);
    setItems(replaced ? items.map((i) => (i.key === replaced.key ? item : i)) : [...items, item]);
    setSelected(item.key);
    setReplacing(null);
    setName("");
    setUrl("");
    setProblem(null);
  };

  const confirm = async () => {
    setSending(true);
    try {
      await onConfirm(items.map(({ name, pricing_url }) => ({ name, pricing_url })));
    } finally {
      setSending(false);
    }
  };

  const selectAlternative = (candidate: ProposedCompetitor) => {
    const item: Item = {
      key: nextKey,
      name: candidate.name,
      pricing_url: candidate.pricing_url,
      proposed: candidate,
    };
    const rest = alternatives.filter((c) => c !== candidate);
    if (items.length < MAX_COMPETITORS) {
      setItems([...items, item]);
    } else if (selectedItem) {
      setItems(items.map((current) => (current.key === selectedItem.key ? item : current)));
      if (selectedItem.proposed) rest.push(selectedItem.proposed);
    } else {
      return;
    }
    setAlternatives(rest);
    setNextKey(nextKey + 1);
    setSelected(item.key);
    setReplacing(null);
  };

  const revealStoredCandidates = () => setVisibleAlternatives(alternatives.length);

  const searchForMoreCandidates = async () => {
    setExpanding(true);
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
      setVisibleAlternatives(merged.length);
      setSearchAdded(updated.search_expansion_added ?? merged.length - alternatives.length);
      setSearchFinished(true);
    } catch {
      // The run page shows the request error; leave the button available for a safe retry.
    } finally {
      setExpanding(false);
    }
  };

  const cols = "md:grid-cols-[minmax(11rem,1.3fr)_repeat(3,minmax(0,1fr))_auto]";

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
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-[64ch] gap-1">
          <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Who is closest to you</h2>
          <p className="text-[0.8125rem] text-muted-foreground">
            Picked from the company directory and a web search, by the tags each one shares with your product.
            No price search starts until you confirm this list.
          </p>
          {proposal.product_tags.length ? (
            <p className="text-[0.8125rem] text-muted-foreground">
              Your product, as the agent read it:{" "}
              <span className="text-foreground">{describeTags(proposal.product_tags)}</span>.
            </p>
          ) : null}
          {proposal.note ? <p className="text-[0.8125rem] text-foreground">{proposal.note}</p> : null}
        </div>
        <Button
          type="button"
          size="lg"
          disabled={!items.length || items.length > MAX_COMPETITORS || sending}
          onClick={confirm}
        >
          <Check aria-hidden="true" />
          Confirm competitors
        </Button>
      </div>

      <div className="grid items-start gap-8 lg:grid-cols-[420px_1fr] xl:gap-12">
        {items.length ? <OverlapMap items={items} selected={selected} onSelect={setSelected} /> : <div />}
        <div className="grid gap-4">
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
                  <span key={k} className="grid">
                    <span className="font-medium">{KIND_HEADINGS[k]}</span>
                    <span>You: {youHave(k) ?? "not known"}</span>
                  </span>
                ))}
                <span />
              </div>
              <ul aria-label="Competitors" className="divide-y divide-border">
                {items.map((item) => {
                  const sel = selected === item.key;
                  return (
                    <li
                      key={item.key}
                      aria-label={item.name}
                      className={cn(
                        "grid grid-cols-[1fr_auto] gap-x-4 gap-y-2 px-4 py-3 transition-colors md:items-start",
                        cols,
                        sel ? "bg-brand-soft" : "hover:bg-muted",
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
                        {item.proposed?.origin === "web search" ? (
                          <span className="mt-1 inline-flex items-center gap-1 rounded-sm border border-dashed border-line-strong px-1.5 py-px text-[11px] text-muted-foreground">
                            <Globe aria-hidden="true" className="size-3" />
                            Web search only
                          </span>
                        ) : null}
                        <span className="sr-only">
                          {item.proposed ? ORIGIN_TEXT[item.proposed.origin] : "Added by you"}.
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
                      <div className="col-start-2 row-start-1 flex items-start gap-1 md:col-start-auto md:row-start-auto">
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`Replace ${item.name}`}
                          aria-pressed={replacing === item.key}
                          onClick={() => {
                            setReplacing(item.key);
                            document.getElementById("competitor-name")?.focus();
                          }}
                        >
                          <Repeat2 aria-hidden="true" />
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`Remove ${item.name}`}
                          onClick={() => {
                            setItems(items.filter((i) => i.key !== item.key));
                            if (replacing === item.key) setReplacing(null);
                          }}
                        >
                          <X aria-hidden="true" />
                        </Button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}

          {alternatives.length > visibleAlternatives ? (
            <Button type="button" variant="outline" onClick={revealStoredCandidates}>
              Reveal all {alternatives.length - visibleAlternatives} stored candidates
            </Button>
          ) : null}
          {!searchFinished ? (
            <Button type="button" variant="outline" disabled={expanding} onClick={searchForMoreCandidates}>
              {expanding ? (
                <LoaderCircle aria-hidden="true" className="animate-spin" />
              ) : (
                <Search aria-hidden="true" />
              )}
              {expanding ? "Searching for more candidates…" : "Search for 8–10 more candidates"}
            </Button>
          ) : searchAdded === 0 ? (
            <p className="text-xs text-muted-foreground">The additional search found no new candidates.</p>
          ) : null}
          {visibleAlternatives > 0 && alternatives.length ? (
            <section aria-label="More candidates" className="grid gap-2 rounded-lg border border-border p-3">
              <div className="grid gap-0.5">
                <h3 className="text-sm font-semibold text-ink-strong">More candidates</h3>
                <p className="text-xs text-muted-foreground">
                  Already ranked from this search. You can still confirm at most {MAX_COMPETITORS}.
                </p>
              </div>
              <ul className="grid gap-2">
                {alternatives.slice(0, visibleAlternatives).map((candidate) => {
                  const replacingName = items.length >= MAX_COMPETITORS ? selectedItem?.name : null;
                  const action = replacingName
                    ? `Replace ${replacingName} with ${candidate.name}`
                    : `Add ${candidate.name}`;
                  return (
                    <li
                      key={`${candidate.kb_id ?? candidate.pricing_url}:${candidate.name}`}
                      className="flex items-center justify-between gap-3 rounded-md bg-muted px-3 py-2"
                    >
                      <span className="grid gap-0.5">
                        <span className="text-sm font-medium text-ink-strong">{candidate.name}</span>
                        <span className="text-xs text-muted-foreground">{candidate.what_it_does}</span>
                      </span>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={items.length >= MAX_COMPETITORS && !selectedItem}
                        onClick={() => selectAlternative(candidate)}
                      >
                        {action}
                      </Button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ) : null}

          <form
            onSubmit={submit}
            aria-label={replaced ? `Replace ${replaced.name}` : "Add a competitor"}
            className={cn(
              "grid gap-2 rounded-lg border p-3",
              replaced ? "border-brand bg-brand-soft" : "border-dashed border-line-strong",
            )}
          >
            <p className="text-xs font-medium text-muted-foreground">
              {replaced ? `Replace ${replaced.name} with` : "Add a competitor"}
            </p>
            <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto]">
              <div className="grid gap-1">
                <label htmlFor="competitor-name" className="sr-only">
                  Competitor name
                </label>
                <Input
                  id="competitor-name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Competitor name"
                  className="h-9"
                />
              </div>
              <div className="grid gap-1">
                <label htmlFor="competitor-pricing" className="sr-only">
                  Pricing page
                </label>
                <Input
                  id="competitor-pricing"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://example.com/pricing"
                  className="h-9"
                />
              </div>
              {replaced ? (
                <div className="flex gap-2">
                  <Button type="submit" className="h-9">
                    Put {name.trim() || "it"} in place of {replaced.name}
                  </Button>
                  <Button type="button" variant="ghost" className="h-9" onClick={() => setReplacing(null)}>
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button type="submit" variant="outline" className="h-9" disabled={full}>
                  <Plus aria-hidden="true" />
                  Add competitor
                </Button>
              )}
            </div>
            {full ? (
              <p className="text-xs text-muted-foreground">{MAX_COMPETITORS} is the most per run.</p>
            ) : null}
            {problem ? (
              <p role="alert" className="text-xs text-destructive">
                {problem}
              </p>
            ) : null}
          </form>
        </div>
      </div>
    </section>
  );
}
