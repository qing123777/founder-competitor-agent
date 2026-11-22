export type FactField = "what_it_does" | "website" | "pricing_page" | "about_page" | "pricing_unit";
export type TagKind = "does" | "customer" | "pricing_unit";

export interface Sourced {
  value: string;
  source_url: string;
  source_date: string;
}

export interface Fact extends Sourced {
  field: FactField;
}

export interface Tag extends Sourced {
  kind: TagKind;
}

export interface Company {
  id: string;
  name: string;
  facts: Fact[];
  tags: Tag[];
}

export interface Directory {
  companies: Company[];
  tags: { kind: TagKind; value: string }[];
}

/** `tags` are `kind:value` strings; a company must have all of them. */
export async function searchCompanies(query: string, tags: string[]): Promise<Directory> {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  for (const t of tags) params.append("tag", t);
  const res = await fetch(`/api/companies?${params}`);
  if (!res.ok) throw new Error(`Could not load the directory (${res.status}).`);
  return res.json();
}
