import { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import {
  type Directory as DirectoryData,
  type FactField,
  type Sourced,
  searchCompanies,
  type TagKind,
} from "./knowledgeApi";

const FIELD_NAMES: Record<FactField, string> = {
  what_it_does: "What it does",
  website: "Website",
  pricing_page: "Pricing page",
  about_page: "About page",
  pricing_unit: "Pricing unit",
};

const TAG_NAMES: Record<TagKind, string> = {
  does: "What it does",
  customer: "Customer type",
  pricing_unit: "Pricing unit",
};

const URL_FIELDS: FactField[] = ["website", "pricing_page", "about_page"];

function host(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

function SourceNote({ item }: { item: Sourced }) {
  return (
    <span className="text-xs text-muted-foreground">
      Source: <a href={item.source_url}>{host(item.source_url)}</a>, read {item.source_date}
    </span>
  );
}

type Search = (query: string, tags: string[]) => Promise<DirectoryData>;

export function Directory({ search = searchCompanies }: { search?: Search }) {
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [data, setData] = useState<DirectoryData | null>(null);
  const [tagOptions, setTagOptions] = useState<DirectoryData["tags"]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    search(query, picked)
      .then((d) => {
        if (!current) return;
        setData(d);
        setTagOptions(d.tags);
        setError(null);
      })
      .catch((e: Error) => {
        if (current) setError(e.message);
      });
    return () => {
      current = false;
    };
  }, [search, query, picked]);

  const toggle = (tag: string) =>
    setPicked((p) => (p.includes(tag) ? p.filter((t) => t !== tag) : [...p, tag]));

  const kinds = [...new Set(tagOptions.map((t) => t.kind))];

  return (
    <section aria-label="Company directory" className="grid gap-5">
      <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Company directory</h2>
      <p className="-mt-3 max-w-[70ch] text-[0.8125rem] text-muted-foreground">
        AI agent companies with basic facts, each with its source and the date it was read. No prices: a run
        reads them live.
      </p>
      <label htmlFor="kb-search" className="-mb-3 text-xs font-medium text-muted-foreground">
        Search companies
      </label>
      <Input
        id="kb-search"
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="voice, support, credit…"
        className="max-w-md"
      />
      {kinds.map((kind) => (
        <fieldset key={kind} className="flex flex-wrap items-center gap-1.5">
          <legend className="mb-1.5 text-xs font-medium text-muted-foreground">{TAG_NAMES[kind]}</legend>
          {tagOptions
            .filter((t) => t.kind === kind)
            .map((t) => {
              const key = `${t.kind}:${t.value}`;
              return (
                <button
                  key={key}
                  type="button"
                  aria-pressed={picked.includes(key)}
                  onClick={() => toggle(key)}
                  className="cursor-pointer rounded-sm border border-input px-2 py-0.5 text-xs transition-colors hover:border-foreground aria-pressed:border-ink-strong aria-pressed:bg-ink-strong aria-pressed:text-primary-foreground"
                >
                  {t.value}
                </button>
              );
            })}
        </fieldset>
      ))}

      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
      {data && data.companies.length === 0 ? (
        <p className="text-muted-foreground">No company matches.</p>
      ) : null}
      {data?.companies.map((c) => (
        <article
          key={c.id}
          aria-labelledby={`kb-${c.id}`}
          className="rounded-lg border border-border p-4 [overflow-wrap:anywhere]"
        >
          <h3 id={`kb-${c.id}`} className="mb-2 font-semibold text-ink-strong">
            {c.name}
          </h3>
          <ul className="grid gap-1.5 text-[0.8125rem]">
            {c.facts.map((f) => (
              <li key={`${f.field}:${f.value}`}>
                <strong className="font-medium">{FIELD_NAMES[f.field]}:</strong>{" "}
                {URL_FIELDS.includes(f.field) ? <a href={f.value}>{f.value}</a> : f.value}{" "}
                <SourceNote item={f} />
              </li>
            ))}
            {c.tags.map((t) => (
              <li key={`tag:${t.kind}:${t.value}`}>
                <strong className="font-medium">Tag, {TAG_NAMES[t.kind].toLowerCase()}:</strong>{" "}
                <span className="rounded-sm border border-border bg-secondary px-1.5 py-px text-xs">
                  {t.value}
                </span>{" "}
                <SourceNote item={t} />
              </li>
            ))}
          </ul>
        </article>
      ))}
    </section>
  );
}
