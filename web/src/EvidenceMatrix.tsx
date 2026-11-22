import type { Claim, ClaimKind } from "./api";
import { SupportCheck } from "./SupportCheck";

const ROW_NAMES: Record<ClaimKind, string> = {
  price: "Plan price",
  included: "Included in the plan",
  basic: "Company facts",
};
const ROW_ORDER: ClaimKind[] = ["price", "included", "basic"];
const SHOW_REASON = new Set(["unknown", "outdated", "conflicting"]);

interface Props {
  claims: Claim[];
}

export function EvidenceMatrix({ claims }: Props) {
  const companies = [...new Set(claims.map((c) => c.company))];
  const rows = ROW_ORDER.filter((k) => claims.some((c) => c.kind === k));

  return (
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
          {rows.map((kind) => (
            <tr key={kind}>
              <th scope="row">{ROW_NAMES[kind]}</th>
              {companies.map((company) => {
                const inCell = claims.filter((c) => c.kind === kind && c.company === company);
                return (
                  <td key={company}>
                    {inCell.length === 0 ? <span className="muted">Not found</span> : null}
                    {inCell.map((c) => (
                      <div key={c.id} className="claim">
                        <div>
                          <span className="value">{c.value_text}</span>
                          <button type="button" className="cite" aria-label={`Citation ${c.citation}`}>
                            [{c.citation}]
                          </button>
                        </div>
                        {c.label ? (
                          <span className={`chip chip-${c.label}`}>{c.label}</span>
                        ) : (
                          <span className="chip">checking</span>
                        )}
                        {c.label && SHOW_REASON.has(c.label) ? <div className="muted">{c.reason}</div> : null}
                        <SupportCheck check={c.support_check} />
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
  );
}
