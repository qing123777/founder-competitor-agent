import { useCallback, useRef, useState } from "react";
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

interface Props {
  runId: string;
  claims: Claim[];
}

export function EvidenceMatrix({ runId, claims }: Props) {
  const [openId, setOpenId] = useState<string | null>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const open = claims.find((c) => c.id === openId);
  const loadSavedPage = useCallback((sourceId: number) => getSavedPage(runId, sourceId), [runId]);
  const byId = new Map(claims.map((c) => [c.id, c]));
  const close = useCallback(() => {
    setOpenId(null);
    opener.current?.focus();
  }, []);
  const companies = [...new Set(claims.map((c) => c.company))];
  const rows = ROW_ORDER.filter((r) => claims.some((c) => rowOf(c) === r));

  return (
    <>
      <div className="matrix-scroll">
        <table className="matrix">
          <thead>
            <tr>
              <td />
              {companies.map((name) => (
                <th key={name} scope="col">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row}>
                <th scope="row">{ROW_NAMES[row]}</th>
                {companies.map((company) => {
                  const inCell = claims
                    .filter((c) => rowOf(c) === row && c.company === company)
                    .sort(notesLast);
                  return (
                    <td key={company}>
                      {inCell.length === 0 ? <span className="muted">Not found</span> : null}
                      {inCell.map((c) => (
                        <div key={c.id} className="claim">
                          <div>
                            {c.plan ? <span className="muted">{c.plan}:</span> : null}{" "}
                            <span className="value">{c.value_text}</span>
                            <button
                              type="button"
                              className="cite"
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
                          {c.label ? (
                            <span className={`chip chip-${c.label}`}>{c.label}</span>
                          ) : (
                            <span className="chip">checking</span>
                          )}
                          {c.label && SHOW_REASON.has(c.label) ? (
                            <div className="muted">{c.reason}</div>
                          ) : null}
                          {c.replaced_by && byId.has(c.replaced_by) ? (
                            <div className="muted">
                              Replaced by{" "}
                              <button
                                type="button"
                                className="cite"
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
