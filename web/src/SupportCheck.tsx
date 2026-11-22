import type { SupportCheckResult } from "./api";

const yesNo = (value: boolean) => (value ? "yes" : "no");

interface Props {
  check: SupportCheckResult | null;
}

/** What the evaluator agent did for one claim. Shown in the claim's cell until the citation side panel exists. */
export function SupportCheck({ check }: Props) {
  if (!check) return <div className="muted support">Not checked by the evaluator agent</div>;
  return (
    <details className="support">
      <summary>What the evaluator agent did</summary>
      <ul>
        <li>Quote on the saved page: {yesNo(check.quote_found)}</li>
        {check.numbers_match !== null ? <li>Numbers match the quote: {yesNo(check.numbers_match)}</li> : null}
        {check.nli_score !== null ? <li>NLI support score: {check.nli_score.toFixed(2)}</li> : null}
      </ul>
    </details>
  );
}
