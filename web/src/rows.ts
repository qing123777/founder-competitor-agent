// The evidence matrix's rows: which row a claim goes in, their names and order. The full matrix
// (EvidenceMatrix.tsx) and the run page's small table (RunProgress.tsx) share them.
import type { Claim } from "./api";

export type Row = "price" | "usage" | "free quota" | "feature" | "basic";

export const ROW_NAMES: Record<Row, string> = {
  price: "Plan price",
  usage: "Included usage",
  "free quota": "Free quota",
  feature: "Key features",
  basic: "Company facts",
};

export const ROW_ORDER: Row[] = ["price", "usage", "free quota", "feature", "basic"];

/** Which row a claim goes in. What a plan includes splits by kind of inclusion; a seat limit is usage. */
export function rowOf(c: Pick<Claim, "kind" | "inclusion">): Row {
  if (c.kind !== "included") return c.kind;
  if (c.inclusion === "free quota" || c.inclusion === "feature") return c.inclusion;
  return "usage";
}
