import { useCallback, useRef, useState } from "react";
import { LabelTag } from "@/components/LabelTag";
import { cn } from "@/lib/utils";
import { type Claim, getSavedPage } from "./api";
import { CitationPanel } from "./CitationPanel";

type Row = "price" | "usage" | "free quota" | "feature" | "basic";
const ROW_NAMES: Record<Row, string> = {
  price: "Plan price",
  usage: "Included usage",
  "free quota": "Free quota",
  feature: "Key features",
  basic: "Company facts",
};
const ROW_ORDER: Row[] = ["price", "usage", "free quota", "feature", "basic"];
/** Which row a claim goes in. What a plan includes splits by kind of inclusion; a seat limit is usage. */
function rowOf(c: Claim): Row {
  if (c.kind !== "included") return c.kind;
  if (c.inclusion === "free quota" || c.inclusion === "feature") return c.inclusion;
  return "usage";
}
const SHOW_REASON = new Set(["unknown", "outdated", "conflicting"]);
// In a cell, the current value comes first and an outdated one after it, as a note.
const notesLast = (a: Claim, b: Claim) => Number(a.label === "outdated") - Number(b.label === "outdated");

const citeButton =
  "ml-1.5 rounded-sm px-1 font-mono text-xs tabular-nums text-muted-foreground underline decoration-line-strong underline-offset-2 transition-colors hover:bg-secondary hover:text-foreground hover:decoration-foreground aria-expanded:bg-brand aria-expanded:text-brand-foreground aria-expanded:no-underline cursor-pointer";

interface Props {
  runId: string;
  claims: Claim[];
  /** Loads a source's saved page; defaults to the API. The design preview passes stub text. */
  loadSavedPage?: (sourceId: number) => Promise<string>;
}

export function EvidenceMatrix({ runId, claims, loadSavedPage: load }: Props) {
  const [openId, setOpenId] = useState<string | null>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const open = claims.find((c) => c.id === openId);
  const loadSavedPage = useCallback(
    (sourceId: number) => (load ? load(sourceId) : getSavedPage(runId, sourceId)),
    [runId, load],
  );
  const byId = new Map(claims.map((c) => [c.id, c]));
  const close = useCallback(() => {
    setOpenId(null);
    opener.current?.focus();
  }, []);
  const companies = [...new Set(claims.map((c) => c.company))];
  const rows = ROW_ORDER.filter((r) => claims.some((c) => rowOf(c) === r));

  return (
    <>
      <div className="overflow-x-auto rounded-lg border border-border bg-card">
        <table
          className="w-full table-fixed border-collapse text-left"
          style={{ minWidth: `${8 + companies.length * 11}rem` }}
        >
          <thead>
            <tr className="border-b border-border">
              <td className="sticky left-0 z-[1] w-32 bg-muted px-4 py-3" />
              {companies.map((name) => (
                <th key={name} scope="col" className="px-4 py-3 text-sm font-semibold text-ink-strong">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((kind) => (
              <tr key={kind} className="border-b border-border last:border-b-0">
                <th
                  scope="row"
                  className="sticky left-0 z-[1] w-32 bg-muted px-4 py-4 align-top text-xs font-medium text-muted-foreground"
                >
                  {ROW_NAMES[kind]}
                </th>
                {companies.map((company) => {
                  const inCell = claims
                    .filter((c) => rowOf(c) === kind && c.company === company)
                    .sort(notesLast);
                  return (
                    <td key={company} className="px-4 py-4 align-top">
                      {inCell.length === 0 ? (
                        <span className="text-xs text-muted-foreground">Not found</span>
                      ) : null}
                      <div className="grid gap-3">
                        {inCell.map((c) => (
                          <div key={c.id} className="grid justify-items-start gap-1.5 animate-drop-in">
                            <div>
                              {c.plan ? (
                                <span className="text-xs text-muted-foreground">{c.plan}: </span>
                              ) : null}
                              <span
                                className={cn(
                                  "value font-semibold text-ink-strong",
                                  c.label === "outdated" &&
                                    "font-normal text-muted-foreground line-through decoration-1",
                                )}
                              >
                                {c.value_text}
                              </span>
                              <button
                                type="button"
                                className={citeButton}
                                aria-label={`Citation ${c.citation}`}
                                aria-expanded={openId === c.id}
                                onClick={(e) => {
                                  opener.current = e.currentTarget;
                                  setOpenId(c.id);
                                }}
                              >
                                [{c.citation}]
                              </button>
                            </div>
                            <LabelTag label={c.label} />
                            {c.label === "conflicting" && c.founder_pick != null ? (
                              <div className="max-w-[32ch] text-xs font-medium text-ink-strong">
                                {c.founder_pick === c.source.id
                                  ? "Your pick on its review card; not verified by the agent"
                                  : "Not your pick on its review card"}
                              </div>
                            ) : null}
                            {c.label && SHOW_REASON.has(c.label) ? (
                              <div className="max-w-[32ch] text-xs text-muted-foreground">{c.reason}</div>
                            ) : null}
                            {c.replaced_by && byId.has(c.replaced_by) ? (
                              <div className="text-xs text-muted-foreground">
                                Replaced by
                                <button
                                  type="button"
                                  className={citeButton}
                                  aria-label={`Replaced by citation ${byId.get(c.replaced_by)?.citation}`}
                                  onClick={(e) => {
                                    opener.current = e.currentTarget;
                                    setOpenId(c.replaced_by ?? null);
                                  }}
                                >
                                  [{byId.get(c.replaced_by)?.citation}]
                                </button>
                              </div>
                            ) : null}
                          </div>
                        ))}
                      </div>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {open ? <CitationPanel claim={open} loadSavedPage={loadSavedPage} onClose={close} /> : null}
    </>
  );
}
