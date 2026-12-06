// What the evidence matrix shows in each row and cell, apart from how it draws them: which claims are
// shown, which hide behind the claim that replaced them, and which need the founder's attention.
import type { Claim, Label } from "./api";
import { ROW_ORDER, type Row, rowOf } from "./rows";

/** The labels whose reason the matrix shows (behind the label): the ones a source did not settle. */
const WITH_REASON: ReadonlySet<Label> = new Set<Label>(["conflicting", "outdated", "unknown"]);

/** The labels the "Needs attention" filter keeps: everything not verified. */
const ATTENTION: ReadonlySet<Label> = new Set<Label>([...WITH_REASON, "company-claimed"]);

/** The reason to show behind a claim's label, or null. */
export const reasonOf = (c: Claim) => (c.label && WITH_REASON.has(c.label) ? c.reason : null);

export const needsAttention = (c: Claim) => c.label != null && ATTENTION.has(c.label);

/** One value in a cell, with the outdated values it replaced (shown only behind its label). */
export interface Entry {
  claim: Claim;
  older: Claim[];
}

export interface MatrixRow {
  kind: Row;
  /** How many competitors have at least one claim in this row, whatever the filter. */
  found: number;
  cells: Map<string, Entry[]>;
}

export interface Matrix {
  companies: string[];
  rows: MatrixRow[];
  /** How many claims need attention, in the whole matrix. */
  attention: number;
}

// In a cell, a current value comes before an outdated one.
const notesLast = (a: Claim, b: Claim) => Number(a.label === "outdated") - Number(b.label === "outdated");

/** A cell's entries. An outdated claim goes behind the claim that replaced it when that claim is in the same
 * cell, following a chain of replacements to the newest one. */
export function cellEntries(inCell: Claim[]): Entry[] {
  const byId = new Map(inCell.map((c) => [c.id, c]));
  const newest = (c: Claim): Claim => {
    let at = c;
    for (let hops = 0; hops < inCell.length; hops++) {
      const next = at.label === "outdated" && at.replaced_by ? byId.get(at.replaced_by) : undefined;
      if (!next) break;
      at = next;
    }
    return at;
  };
  const shown = inCell.filter((c) => newest(c) === c).sort(notesLast);
  return shown.map((claim) => ({ claim, older: inCell.filter((c) => c !== claim && newest(c) === claim) }));
}

// Only a cell's current values count: an outdated value that a newer one in the cell replaced is settled.
const entryNeedsAttention = (e: Entry) => needsAttention(e.claim);

/** The matrix's columns, rows and cells; with `onlyAttention`, only entries that need attention, and only
 * rows that keep one. */
export function buildMatrix(claims: Claim[], onlyAttention: boolean): Matrix {
  const companies = [...new Set(claims.map((c) => c.company))];
  const rows: MatrixRow[] = [];
  let attention = 0;
  for (const kind of ROW_ORDER) {
    const inRow = claims.filter((c) => rowOf(c) === kind);
    if (inRow.length === 0) continue;
    const cells = new Map<string, Entry[]>();
    for (const company of companies) {
      const entries = cellEntries(inRow.filter((c) => c.company === company));
      const needing = entries.filter(entryNeedsAttention);
      attention += needing.length;
      cells.set(company, onlyAttention ? needing : entries);
    }
    if (onlyAttention && [...cells.values()].every((e) => e.length === 0)) continue;
    const found = companies.filter((company) => inRow.some((c) => c.company === company)).length;
    rows.push({ kind, found, cells });
  }
  return { companies, rows, attention };
}
