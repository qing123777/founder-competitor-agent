import { Check, Minus, X } from "lucide-react";
import type { SupportCheckResult } from "./api";

const yesNo = (value: boolean) => (value ? "yes" : "no");

interface Props {
  check: SupportCheckResult | null;
  /** Search rounds the claim used (the page it came from counts as the first). */
  rounds?: number;
  /** False inside a fold that already names it ("How it was checked"). */
  heading?: boolean;
}

function Mark({ ok }: { ok: boolean | null }) {
  const Icon = ok === null ? Minus : ok ? Check : X;
  return (
    <Icon
      aria-hidden="true"
      className={ok === false ? "size-3.5 text-destructive" : "size-3.5 text-ink-strong"}
      strokeWidth={2.5}
    />
  );
}

const row = "flex items-center gap-2";

/** What the evaluator agent did for one claim. Shown in the citation side panel. */
export function SupportCheck({ check, rounds, heading = true }: Props) {
  return (
    <section className="grid gap-2" aria-label="What the evaluator agent did">
      {heading ? <h3 className="text-[0.8125rem] font-semibold">What the evaluator agent did</h3> : null}
      {check ? (
        <ul className="grid gap-1 text-[0.8125rem]">
          <li className={row}>
            <Mark ok={check.quote_found} />
            <span>Quote on the saved page: {yesNo(check.quote_found)}</span>
          </li>
          {check.numbers_match !== null ? (
            <li className={row}>
              <Mark ok={check.numbers_match} />
              <span>Numbers match the quote: {yesNo(check.numbers_match)}</span>
            </li>
          ) : null}
          {check.value_in_quote ? (
            <li className={row}>
              <Mark ok={true} />
              <span>Value written word for word in the quote: yes</span>
            </li>
          ) : null}
          {check.nli_score !== null ? (
            <li className={row}>
              <Mark ok={null} />
              <span>NLI support score: {check.nli_score.toFixed(2)}</span>
            </li>
          ) : null}
          {rounds !== undefined ? (
            <li className={row}>
              <Mark ok={null} />
              <span>Search rounds used: {rounds}</span>
            </li>
          ) : null}
        </ul>
      ) : (
        <p className="text-xs text-muted-foreground">Not checked by the evaluator agent</p>
      )}
    </section>
  );
}
