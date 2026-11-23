// Screen 2 mock (#11): the competitor overlap map plus the overlap table. Stub data, in memory only.
import { ArrowRight, Check, ChevronDown, Globe, Plus, Repeat2, X } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import {
  isShared,
  MAX_COMPETITORS,
  PRODUCT_DESCRIPTION,
  PRODUCT_TAGS,
  PROPOSALS,
  type Proposal,
  SPARES,
  sharedCount,
  TAG_KIND_NAMES,
  TAG_KINDS,
} from "./previewData";

/* ------------------------------------------------------------------ list state */

function useCompetitorList() {
  const [list, setList] = useState<Proposal[]>(PROPOSALS);
  const [confirmed, setConfirmed] = useState(false);
  const all = [...PROPOSALS, ...SPARES];
  const spares = all
    .filter((p) => !list.some((l) => l.id === p.id))
    .sort((a, b) => sharedCount(b) - sharedCount(a));
  return {
    list,
    spares,
    confirmed,
    full: list.length >= MAX_COMPETITORS,
    remove: (id: string) => setList((l) => l.filter((p) => p.id !== id)),
    add: (p: Proposal) =>
      setList((l) => (l.length < MAX_COMPETITORS && !l.some((x) => x.id === p.id) ? [...l, p] : l)),
    replace: (oldId: string, p: Proposal) => setList((l) => l.map((x) => (x.id === oldId ? p : x))),
    confirm: () => setConfirmed(true),
    edit: () => setConfirmed(false),
  };
}
type ListApi = ReturnType<typeof useCompetitorList>;

/* ------------------------------------------------------------------ the overlap map */

const C = 200;
/** Ring radius by tags shared: 3 → inner ring, 2 → middle, 1 or 0 → outer. */
const RING: Record<number, number> = { 3: 72, 2: 124, 1: 172, 0: 172 };

function place(list: Proposal[]) {
  const byRing = new Map<number, Proposal[]>();
  for (const p of list) {
    const r = RING[sharedCount(p)];
    byRing.set(r, [...(byRing.get(r) ?? []), p]);
  }
  const out: { p: Proposal; x: number; y: number }[] = [];
  for (const [r, ps] of byRing) {
    ps.forEach((p, i) => {
      // Spread over the ring, leaving a gap at the top for the ring's label; rings are staggered so
      // names on neighbouring rings do not line up.
      const gap = (40 * Math.PI) / 180;
      const span = 2 * Math.PI - 2 * gap;
      const stagger = r === RING[2] ? 0.45 : r === RING[3] ? 0.2 : 0;
      const a = -Math.PI / 2 + gap + (span * (i + 0.5)) / ps.length + stagger * (span / ps.length / 2);
      out.push({ p, x: C + r * Math.cos(a), y: C + r * Math.sin(a) });
    });
  }
  return out;
}

function OverlapMap({
  list,
  selected,
  onSelect,
}: {
  list: Proposal[];
  selected: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <figure className="grid gap-3">
      <div className="relative mx-auto aspect-square w-full max-w-[400px]">
        <svg viewBox="0 0 400 400" aria-hidden="true" className="absolute inset-0 size-full select-none">
          {[172, 124, 72].map((r, i) => (
            <circle
              key={r}
              cx={C}
              cy={C}
              r={r}
              fill={["oklch(0.985 0 0)", "oklch(0.965 0 0)", "oklch(0.94 0 0)"][i]}
              stroke="oklch(0.86 0 0)"
            />
          ))}
          {[
            { r: 172, text: "1 or 0 shared" },
            { r: 124, text: "2 shared" },
            { r: 72, text: "3 shared" },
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
          <circle cx={C} cy={C} r={26} className="fill-ink-strong" />
          <text
            x={C}
            y={C + 4}
            textAnchor="middle"
            className="fill-primary-foreground text-[11px] font-semibold"
          >
            You
          </text>
        </svg>
        {place(list).map(({ p, x, y }) => {
          const sel = selected === p.id;
          const web = p.origin === "web";
          // Names sit outward, except near the left and right edges, where they turn inward to stay on screen.
          const left = Math.abs(x - C) > 110 ? x > C : x < C;
          return (
            <button
              key={p.id}
              type="button"
              aria-pressed={sel}
              aria-label={`${p.name}, ${sharedCount(p)} of 3 tags shared${web ? ", found by web search only" : ""}`}
              onClick={() => onSelect(p.id)}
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
                  "size-5 shrink-0 rounded-full border-2 border-ink-strong transition-colors duration-200",
                  web && "border-dashed",
                  sel ? "bg-ink-strong" : "bg-background",
                )}
              />
              <span
                className={cn(
                  "rounded-sm bg-background/80 px-1 whitespace-nowrap",
                  sel ? "font-semibold text-ink-strong" : "text-foreground",
                )}
              >
                {p.name}
              </span>
            </button>
          );
        })}
      </div>
      <figcaption className="grid justify-items-center gap-1 text-xs text-muted-foreground">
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
            Found by web search only
          </span>
        </span>
      </figcaption>
    </figure>
  );
}

/* ------------------------------------------------------------------ the overlap table */

function SwapMenu({ api, label, onPick }: { api: ListApi; label: string; onPick: (p: Proposal) => void }) {
  return (
    <DropdownMenuContent align="end" className="w-64">
      <DropdownMenuLabel className="text-xs font-medium text-muted-foreground">{label}</DropdownMenuLabel>
      {api.spares.map((s) => (
        <DropdownMenuItem key={s.id} onSelect={() => onPick(s)} className="justify-between">
          <span className="flex items-center gap-1.5">
            {s.name}
            {s.origin === "web" ? <Globe aria-label="web search" className="size-3" /> : null}
          </span>
          <span className="font-mono text-[11px] text-muted-foreground">{sharedCount(s)} shared</span>
        </DropdownMenuItem>
      ))}
    </DropdownMenuContent>
  );
}

function OverlapTable({
  api,
  selected,
  onSelect,
}: {
  api: ListApi;
  selected: string | null;
  onSelect: (id: string | null) => void;
}) {
  const cols = "md:grid-cols-[minmax(10rem,1.3fr)_repeat(3,minmax(0,1fr))_auto]";
  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <div
        className={cn(
          "hidden gap-4 border-b border-border bg-muted px-4 py-2.5 text-xs text-muted-foreground md:grid",
          cols,
        )}
      >
        <span className="font-medium">Competitor</span>
        {TAG_KINDS.map((k) => (
          <span key={k} className="grid">
            <span className="font-medium">{TAG_KIND_NAMES[k]}</span>
            <span>You: {PRODUCT_TAGS.find((t) => t.kind === k)?.value}</span>
          </span>
        ))}
        <span className="sr-only">Actions</span>
      </div>
      <ul className="divide-y divide-border">
        {api.list.map((p) => {
          const sel = selected === p.id;
          return (
            <li
              key={p.id}
              className={cn(
                "grid grid-cols-[1fr_auto] gap-x-4 gap-y-2 px-4 py-3 transition-colors md:items-start",
                cols,
                sel ? "bg-secondary" : "hover:bg-muted",
              )}
            >
              <button
                type="button"
                onClick={() => onSelect(sel ? null : p.id)}
                aria-pressed={sel}
                className="grid cursor-pointer justify-items-start gap-0.5 text-left"
              >
                <span className="flex items-center gap-2 font-semibold text-ink-strong">
                  {p.name}
                  <span className="font-mono text-[11px] font-normal text-muted-foreground">
                    {sharedCount(p)}/3
                  </span>
                </span>
                <span className="text-xs text-muted-foreground">{p.whatItDoes}</span>
                {p.origin === "web" ? (
                  <span className="mt-1 inline-flex items-center gap-1 rounded-sm border border-dashed border-line-strong px-1.5 py-px text-[11px] text-muted-foreground">
                    <Globe aria-hidden="true" className="size-3" />
                    Web search only
                  </span>
                ) : null}
              </button>
              <div className="col-span-2 row-start-2 flex flex-wrap gap-1.5 md:contents">
                {TAG_KINDS.map((k) => {
                  const tag = p.tags.find((t) => t.kind === k);
                  if (!tag)
                    return (
                      <span key={k} className="text-xs text-muted-foreground md:pt-0.5">
                        <span className="md:hidden">{TAG_KIND_NAMES[k]}: </span>not known
                      </span>
                    );
                  const hit = isShared(tag);
                  return (
                    <span key={k} className="md:pt-0.5">
                      <span
                        className={cn(
                          "inline-flex items-center gap-1 rounded-sm border px-1.5 py-px text-left text-xs",
                          hit
                            ? "border-ink-strong bg-background font-semibold text-ink-strong"
                            : "border-transparent bg-secondary text-muted-foreground",
                        )}
                      >
                        {hit ? <Check aria-hidden="true" className="size-3" strokeWidth={2.5} /> : null}
                        <span className="md:hidden">{TAG_KIND_NAMES[k]}: </span>
                        {tag.value}
                        {hit ? <span className="sr-only"> (shared with you)</span> : null}
                      </span>
                    </span>
                  );
                })}
              </div>
              <div className="col-start-2 row-start-1 flex items-start gap-1 md:col-start-auto md:row-start-auto">
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button type="button" variant="ghost" size="icon-sm" aria-label={`Replace ${p.name}`}>
                      <Repeat2 aria-hidden="true" />
                    </Button>
                  </DropdownMenuTrigger>
                  <SwapMenu
                    api={api}
                    label={`Replace ${p.name} with`}
                    onPick={(s) => {
                      api.replace(p.id, s);
                      onSelect(s.id);
                    }}
                  />
                </DropdownMenu>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove ${p.name}`}
                  onClick={() => api.remove(p.id)}
                >
                  <X aria-hidden="true" />
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function AddRow({ api, onAdded }: { api: ListApi; onAdded: (id: string) => void }) {
  const [name, setName] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const n = name.trim();
    if (!n || api.full) return;
    const p: Proposal = {
      id: `user-${n.toLowerCase()}`,
      name: n,
      website: "",
      origin: "web",
      whatItDoes: "Added by you. The agent reads its pages during the run.",
      tags: [],
    };
    api.add(p);
    onAdded(p.id);
    setName("");
  };
  return (
    <div className="flex flex-wrap items-center gap-2">
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button type="button" variant="outline" size="sm" disabled={api.full}>
            <Plus aria-hidden="true" />
            Add a suggestion
            <ChevronDown aria-hidden="true" />
          </Button>
        </DropdownMenuTrigger>
        <SwapMenu
          api={api}
          label="Next closest"
          onPick={(s) => {
            api.add(s);
            onAdded(s.id);
          }}
        />
      </DropdownMenu>
      <form onSubmit={submit} className="flex min-w-0 basis-full gap-2 sm:basis-auto sm:flex-1 sm:max-w-xs">
        <Input
          aria-label="Add a competitor by name or website"
          placeholder="Or add by name or website"
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={api.full}
          className="h-8 text-[0.8125rem]"
        />
        <Button type="submit" variant="ghost" size="sm" disabled={api.full || !name.trim()}>
          Add
        </Button>
      </form>
      {api.full ? (
        <span className="basis-full text-xs text-muted-foreground sm:basis-auto">
          {MAX_COMPETITORS} is the most per run.
        </span>
      ) : null}
    </div>
  );
}

/* ------------------------------------------------------------------ the screen */

export function CompetitorConfirm({ nextHref }: { nextHref: string }) {
  const api = useCompetitorList();
  const [selected, setSelected] = useState<string | null>("tidio");

  if (api.confirmed) {
    return (
      <section aria-label="Competitors confirmed" className="grid max-w-2xl gap-3 animate-drop-in">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">
          Reading prices for {api.list.length} competitors
        </h2>
        <p className="text-muted-foreground">{api.list.map((p) => p.name).join(", ")}</p>
        <div className="flex gap-2">
          <Button asChild>
            <a href={nextHref} className="text-primary-foreground no-underline">
              Watch the run
              <ArrowRight aria-hidden="true" />
            </a>
          </Button>
          <Button type="button" variant="ghost" onClick={api.edit}>
            Change the list
          </Button>
        </div>
      </section>
    );
  }

  return (
    <section aria-label="Competitor confirmation" className="grid gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-[60ch] gap-1">
          <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Who is closest to you</h2>
          <p className="text-[0.8125rem] text-muted-foreground">
            Picked from the company directory and a web search, by the tags each one shares with your product:{" "}
            <span className="text-foreground">{PRODUCT_DESCRIPTION}</span>
          </p>
        </div>
        <Button type="button" size="lg" onClick={api.confirm} disabled={api.list.length === 0}>
          <Check aria-hidden="true" />
          Confirm {api.list.length} competitors
        </Button>
      </div>

      <div className="grid items-start gap-8 lg:grid-cols-[400px_1fr]">
        <OverlapMap list={api.list} selected={selected} onSelect={setSelected} />
        <div className="grid gap-3">
          <OverlapTable api={api} selected={selected} onSelect={setSelected} />
          <AddRow api={api} onAdded={setSelected} />
        </div>
      </div>
    </section>
  );
}
