import type { SupportCheckResult } from "./api";

const yesNo = (value: boolean) => (value ? "yes" : "no");

interface Props {
  check: SupportCheckResult | null;
}

/** What the evaluator agent did for one claim. Shown in the citation side panel. */
export function SupportCheck({ check }: Props) {
  return (
    <section className="support" aria-labelledby="support-heading">
      <h3 id="support-heading">What the evaluator agent did</h3>
      {check ? (
        <ul>
          <li>Quote on the saved page: {yesNo(check.quote_found)}</li>
          {check.numbers_match !== null ? (
            <li>Numbers match the quote: {yesNo(check.numbers_match)}</li>
          ) : null}
          {check.nli_score !== null ? <li>NLI support score: {check.nli_score.toFixed(2)}</li> : null}
        </ul>
      ) : (
        <p className="muted">Not checked by the evaluator agent</p>
      )}
    </section>
  );
}
