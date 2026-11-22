import { useEffect, useState } from "react";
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
    <span className="source">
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
    <section aria-label="Company directory" className="directory">
      <h2>Company directory</h2>
      <p className="hint">
        AI agent companies with basic facts, each with its source and the date it was read. No prices: a run
        reads them live.
      </p>
      <label htmlFor="kb-search">Search companies</label>
      <input
        id="kb-search"
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="voice, support, credit…"
      />
      {kinds.map((kind) => (
        <fieldset key={kind} className="tag-filter">
          <legend>{TAG_NAMES[kind]}</legend>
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
                >
                  {t.value}
                </button>
              );
            })}
        </fieldset>
      ))}

      {error ? <p role="alert">{error}</p> : null}
      {data && data.companies.length === 0 ? <p>No company matches.</p> : null}
      {data?.companies.map((c) => (
        <article key={c.id} aria-labelledby={`kb-${c.id}`} className="company">
          <h3 id={`kb-${c.id}`}>{c.name}</h3>
          <ul>
            {c.facts.map((f) => (
              <li key={`${f.field}:${f.value}`}>
                <strong>{FIELD_NAMES[f.field]}:</strong>{" "}
                {URL_FIELDS.includes(f.field) ? <a href={f.value}>{f.value}</a> : f.value}{" "}
                <SourceNote item={f} />
              </li>
            ))}
            {c.tags.map((t) => (
              <li key={`tag:${t.kind}:${t.value}`}>
                <strong>Tag, {TAG_NAMES[t.kind].toLowerCase()}:</strong>{" "}
                <span className="tag">{t.value}</span> <SourceNote item={t} />
              </li>
            ))}
          </ul>
        </article>
      ))}
    </section>
  );
}
