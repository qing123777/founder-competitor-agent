export type Label = "verified" | "company-claimed" | "outdated" | "conflicting" | "unknown";
export type ClaimKind = "price" | "included" | "basic";

/** What the evaluator agent's support check found. */
export interface SupportCheckResult {
  quote_found: boolean;
  numbers_match: boolean | null;
  nli_score: number | null;
}

export interface Claim {
  id: string;
  company: string;
  plan: string;
  kind: ClaimKind;
  value_text: string;
  quote: string;
  /** Empty while the evaluator agent is still checking the claim. */
  label: Label | null;
  reason: string | null;
  citation: number;
  source_url: string;
  support_check: SupportCheckResult | null;
}

export interface Run {
  id: string;
  status: "running" | "done" | "failed";
  product_description: string;
  error: string | null;
  claims: Claim[];
}

export async function startRun(productDescription: string, competitorUrl: string): Promise<string> {
  const res = await fetch("/api/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ product_description: productDescription, competitor_url: competitorUrl }),
  });
  if (!res.ok) throw new Error(`Could not start the run (${res.status}).`);
  return (await res.json()).id;
}

export async function getRun(id: string): Promise<Run> {
  const res = await fetch(`/api/runs/${id}`);
  if (!res.ok) throw new Error(`Could not load the run (${res.status}).`);
  return res.json();
}
