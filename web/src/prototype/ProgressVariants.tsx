// PROTOTYPE (throwaway, branch prototype-11-13).
// Three variants of the #13 live progress view of the main agent and the evaluator agent, switchable via
// ?variant=, on #/prototype/progress. A fake clock plays a scripted run; nothing talks to the API.
import { useEffect, useRef, useState } from "react";
import type { ClaimKind } from "../api";
import {
  CLAIMS,
  type ClaimNow,
  COMPANIES,
  claimsAt,
  clock,
  isEval,
  isMain,
  type ProtoClaim,
  recentEvents,
  type Step,
  useRunClock,
} from "./progressStub";

const ROW_NAMES: Record<ClaimKind, string> = {
  price: "Plan price",
  included: "Included in the plan",
  basic: "Company facts",
};
const ROWS: ClaimKind[] = ["price", "included", "basic"];

type Clock = ReturnType<typeof useRunClock>;

/* ---------------------------------------------------------------- shared pieces */

function RunBar({ c, children }: { c: Clock; children?: React.ReactNode }) {
  const labelled = claimsAt(c.t).filter((x) => x.current.step === "labelled").length;
  return (
    <div className="g-runbar">
      <div>
        <strong>{c.done ? "Run finished" : "Run in progress"}</strong>{" "}
        <span className="muted">
          {clock(c.t)} · {labelled} of {CLAIMS.length} claims labelled
        </span>
      </div>
      {children}
      <div className="g-runbar-btns">
        {!c.done ? (
          <button type="button" className="p-btn-ghost" onClick={c.toggle}>
            {c.playing ? "Pause" : "Resume"}
          </button>
        ) : null}
        <button type="button" className="p-btn-secondary" onClick={c.replay}>
          Replay
        </button>
      </div>
    </div>
  );
}

const ACTOR: Record<Step, "main" | "eval"> = {
  found: "main",
  searching: "main",
  handed: "main",
  checking: "eval",
  sentback: "eval",
  labelled: "eval",
};

function ClaimDetails({ claim, t, onClose }: { claim: ProtoClaim; t: number; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  const past = claim.events.filter((e) => e.t <= t);
  const labelled = past.some((e) => e.step === "labelled");
  return (
    <aside className="citation-panel" role="dialog" aria-modal="false" aria-labelledby="g-details-heading">
      <header className="citation-head">
        <h2 id="g-details-heading">
          {claim.company} · {claim.plan}
        </h2>
        <button type="button" ref={closeRef} className="close" onClick={onClose}>
          Close
        </button>
      </header>
      <p>
        <span className="muted">{ROW_NAMES[claim.kind]}: </span>
        <span className="value">{claim.value}</span>{" "}
        {labelled ? (
          <span className={`chip chip-${claim.label}`}>{claim.label}</span>
        ) : (
          <span className="chip">in progress</span>
        )}
      </p>
      {labelled && claim.reason ? <p className="muted">{claim.reason}</p> : null}
      <dl className="source-details">
        <dt>Quote</dt>
        <dd>“{claim.quote}”</dd>
        <dt>Source</dt>
        <dd>{claim.source}</dd>
      </dl>
      <section>
        <h3>What happened</h3>
        <ol className="g-steps">
          {past.map((e) => (
            <li
              key={e.t}
              className={`g-step g-step-${ACTOR[e.step]} ${e.step === "sentback" ? "g-step-back" : ""}`}
            >
              <span className="g-step-time">{clock(e.t)}</span>
              <span className="g-step-who">
                {ACTOR[e.step] === "main" ? "Main agent" : "Evaluator agent"}
              </span>
              <span>{e.caption}</span>
            </li>
          ))}
        </ol>
      </section>
    </aside>
  );
}

/** The evidence matrix, filled with each claim once it is labelled. */
function LiveMatrix({
  now,
  onOpen,
  pending,
}: {
  now: ClaimNow[];
  onOpen: (id: string) => void;
  /** Variant C: show claims still on the way, with where they are. */
  pending?: (n: ClaimNow) => React.ReactNode;
}) {
  return (
    <div className="matrix-scroll">
      <table className="matrix g-fixed">
        <thead>
          <tr>
            <td />
            {COMPANIES.map((c) => (
              <th key={c} scope="col">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map((kind) => (
            <tr key={kind}>
              <th scope="row">{ROW_NAMES[kind]}</th>
              {COMPANIES.map((company) => {
                const inCell = now.filter((n) => n.claim.kind === kind && n.claim.company === company);
                const shown = pending ? inCell : inCell.filter((n) => n.current.step === "labelled");
                return (
                  <td key={company}>
                    {shown.length === 0 ? <span className="muted">—</span> : null}
                    {shown.map((n) =>
                      n.current.step === "labelled" ? (
                        <button
                          type="button"
                          key={n.claim.id}
                          className="claim g-cell g-drop"
                          onClick={() => onOpen(n.claim.id)}
                        >
                          <span>
                            <span className="value">{n.claim.value}</span>
                            <span className="cite">[{n.claim.citation}]</span>
                          </span>
                          <span className={`chip chip-${n.claim.label}`}>{n.claim.label}</span>
                          {n.claim.reason ? <span className="muted">{n.claim.reason}</span> : null}
                        </button>
                      ) : (
                        <button
                          type="button"
                          key={n.claim.id}
                          className="claim g-cell g-pending"
                          onClick={() => onOpen(n.claim.id)}
                        >
                          {pending?.(n)}
                        </button>
                      ),
                    )}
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

function useDetails() {
  const [openId, setOpenId] = useState<string | null>(null);
  const open = CLAIMS.find((c) => c.id === openId) ?? null;
  return { open, setOpenId, close: () => setOpenId(null) };
}

/* ---------------------------------------------------------------- Variant A: two friendly agents */

function MainAgentIcon({ busy }: { busy: boolean }) {
  return (
    <svg viewBox="0 0 100 100" className={`a-bot ${busy ? "a-bot-busy" : ""}`} aria-hidden="true">
      <ellipse cx="50" cy="92" rx="26" ry="4" className="a-shadow" />
      <line x1="50" y1="14" x2="50" y2="24" className="a-stroke" />
      <circle cx="50" cy="11" r="5" className="a-main-fill" />
      <rect x="18" y="24" width="64" height="58" rx="28" className="a-main-body" />
      <circle cx="39" cy="50" r="5" className="a-eye" />
      <circle cx="61" cy="50" r="5" className="a-eye" />
      <circle cx="31" cy="61" r="4" className="a-blush" />
      <circle cx="69" cy="61" r="4" className="a-blush" />
      <path d="M43 62 q7 6 14 0" className="a-stroke" fill="none" />
      {/* magnifier */}
      <circle cx="80" cy="70" r="9" className="a-glass" />
      <line x1="86" y1="77" x2="93" y2="85" className="a-stroke a-thick" />
    </svg>
  );
}

function EvalAgentIcon({ busy }: { busy: boolean }) {
  return (
    <svg viewBox="0 0 100 100" className={`a-bot ${busy ? "a-bot-busy" : ""}`} aria-hidden="true">
      <ellipse cx="50" cy="92" rx="26" ry="4" className="a-shadow" />
      <path d="M30 28 L38 14 L46 26" className="a-eval-fill" />
      <path d="M54 26 L62 14 L70 28" className="a-eval-fill" />
      <rect x="18" y="24" width="64" height="58" rx="28" className="a-eval-body" />
      <circle cx="39" cy="50" r="8" className="a-lens" />
      <circle cx="61" cy="50" r="8" className="a-lens" />
      <line x1="47" y1="50" x2="53" y2="50" className="a-stroke" />
      <circle cx="39" cy="50" r="3.5" className="a-eye" />
      <circle cx="61" cy="50" r="3.5" className="a-eye" />
      <path d="M44 66 q6 4 12 0" className="a-stroke" fill="none" />
      {/* clipboard tick */}
      <circle cx="18" cy="72" r="10" className="a-badge" />
      <path d="M13 72 l4 4 l7 -8" className="a-stroke a-white" fill="none" />
    </svg>
  );
}

export function ProgressA() {
  const c = useRunClock();
  const d = useDetails();
  const now = claimsAt(c.t);
  const atMain = now.filter((n) => isMain(n.current.step));
  const atEval = now.filter((n) => isEval(n.current.step));
  const moving = now.filter((n) => n.current.step === "handed" || n.current.step === "sentback");
  const recent = recentEvents(c.t, 3);

  return (
    <section className="a-wrap" aria-label="Run progress">
      <RunBar c={c} />
      <div className="a-stage">
        <div className="a-agent">
          <MainAgentIcon busy={atMain.length > 0 && !c.done} />
          <div className="a-name">Main agent</div>
          <div className="a-held">
            {atMain.map((n) => (
              <button
                key={n.claim.id}
                type="button"
                className="a-pill"
                onClick={() => d.setOpenId(n.claim.id)}
              >
                {n.claim.company}
              </button>
            ))}
          </div>
        </div>

        <div className="a-track" aria-hidden="true">
          <div className="a-line" />
          {moving.map((n) => {
            const back = n.current.step === "sentback";
            const x = back ? 1 - n.frac : n.frac;
            return (
              <div
                key={n.claim.id}
                className={`a-token ${back ? "a-token-back" : ""}`}
                style={{ left: `${x * 100}%` }}
              >
                <span className="a-arrow">{back ? "←" : "→"}</span> {n.claim.company}
              </div>
            );
          })}
        </div>

        <div className="a-agent">
          <EvalAgentIcon busy={atEval.length > 0 && !c.done} />
          <div className="a-name">Evaluator agent</div>
          <div className="a-held">
            {atEval.map((n) => (
              <button
                key={n.claim.id}
                type="button"
                className="a-pill"
                onClick={() => d.setOpenId(n.claim.id)}
              >
                {n.claim.company}
              </button>
            ))}
          </div>
        </div>
      </div>

      <ul className="a-captions" aria-live="polite">
        {c.t < 1 ? <li className="a-cap a-cap-new">Starting: reading the pricing pages…</li> : null}
        {recent.map((e, i) => (
          <li
            key={`${e.claim.id}-${e.t}`}
            className={`a-cap a-cap-${ACTOR[e.step]} ${i === 0 ? "a-cap-new" : ""} ${e.step === "sentback" ? "a-cap-back" : ""}`}
          >
            <span className="a-cap-who">{e.claim.company}</span> {e.caption}
          </li>
        ))}
      </ul>

      <h2 className="a-matrix-title">Evidence matrix</h2>
      <LiveMatrix now={now} onOpen={d.setOpenId} />
      {d.open ? <ClaimDetails claim={d.open} t={c.t} onClose={d.close} /> : null}
    </section>
  );
}

/* ---------------------------------------------------------------- Variant B: two lanes, one row per claim */

function laneText(n: ClaimNow) {
  const s = n.current.step;
  const main =
    s === "found"
      ? n.sentBack
        ? "Found again"
        : "Found"
      : s === "searching"
        ? "Searching again, round 2 of 3…"
        : s === "handed"
          ? "Handing over"
          : "Found ✓";
  const evalText =
    s === "checking"
      ? "Checking…"
      : s === "sentback"
        ? "Sent back"
        : s === "labelled"
          ? "Checked ✓"
          : n.sentBack
            ? "Sent back earlier"
            : "Waiting";
  return { main, evalText };
}

export function ProgressB() {
  const c = useRunClock();
  const d = useDetails();
  const now = claimsAt(c.t);

  return (
    <section className="b-wrap" aria-label="Run progress">
      <RunBar c={c} />
      <div className="b-lanes" role="table" aria-label="Claims in progress">
        <div className="b-row b-headrow" role="row">
          <span role="columnheader">Claim</span>
          <span role="columnheader">Main agent</span>
          <span role="columnheader" className="b-mid">
            <span className="p-sr">Hand-overs</span>
          </span>
          <span role="columnheader">Evaluator agent</span>
          <span role="columnheader">Label</span>
        </div>
        {now.length === 0 ? (
          <p className="muted b-empty">The main agent is reading the first pricing page…</p>
        ) : null}
        {now.map((n) => {
          const s = n.current.step;
          const { main, evalText } = laneText(n);
          const arrows = n.past.filter((e) => e.step === "handed" || e.step === "sentback");
          const active = d.open?.id === n.claim.id;
          return (
            <div
              key={n.claim.id}
              role="row"
              tabIndex={0}
              className={`b-row b-claim ${active ? "b-active" : ""}`}
              onClick={() => d.setOpenId(n.claim.id)}
              onKeyDown={(e) => e.key === "Enter" && d.setOpenId(n.claim.id)}
            >
              <span role="cell" className="b-what">
                <span className="value">{n.claim.company}</span> · {n.claim.plan}
                <span className="muted"> {ROW_NAMES[n.claim.kind].toLowerCase()}</span>
              </span>
              <span role="cell" className={`b-lane ${isMain(s) || s === "handed" ? "b-lane-on" : ""}`}>
                <span className="b-lane-name">Main agent</span>
                {main}
              </span>
              <span role="cell" className="b-mid b-arrows" aria-label="Hand-overs">
                {arrows.map((e) => {
                  const live = e === n.current;
                  return (
                    <span
                      key={e.t}
                      className={`b-arrow ${e.step === "sentback" ? "b-arrow-back" : ""} ${live ? "b-arrow-live" : ""}`}
                      title={e.caption}
                    >
                      {e.step === "sentback" ? "←" : "→"}
                    </span>
                  );
                })}
              </span>
              <span role="cell" className={`b-lane ${isEval(s) || s === "sentback" ? "b-lane-on" : ""}`}>
                <span className="b-lane-name">Evaluator agent</span>
                {evalText}
                {s === "sentback" || (n.sentBack && s !== "labelled") ? (
                  <span className="muted b-sub">Quote not on the page</span>
                ) : null}
              </span>
              <span role="cell">
                {s === "labelled" ? (
                  <span className={`chip chip-${n.claim.label}`}>{n.claim.label}</span>
                ) : (
                  <span className="chip">in progress</span>
                )}
              </span>
            </div>
          );
        })}
      </div>

      <h2>Evidence matrix</h2>
      <LiveMatrix now={now} onOpen={d.setOpenId} />
      {d.open ? <ClaimDetails claim={d.open} t={c.t} onClose={d.close} /> : null}
    </section>
  );
}

/* ---------------------------------------------------------------- Variant C: the matrix fills itself */

function pendingCell(n: ClaimNow) {
  const s = n.current.step;
  const where =
    s === "found"
      ? "Found by the main agent"
      : s === "handed"
        ? "→ to the evaluator agent"
        : s === "checking"
          ? "Evaluator agent checking"
          : s === "sentback"
            ? "← sent back: quote not on the page"
            : "Main agent searching again";
  return (
    <>
      <span className="value g-faint">{n.claim.value}</span>
      <span className={`c-where ${s === "sentback" || s === "searching" ? "c-where-back" : ""}`}>
        <i className="c-spin" /> {where}
      </span>
    </>
  );
}

export function ProgressC() {
  const c = useRunClock();
  const d = useDetails();
  const now = claimsAt(c.t);
  const count = (f: (s: Step) => boolean) => now.filter((n) => f(n.current.step)).length;
  const mainNow = recentEvents(c.t, 20).find((e) => ACTOR[e.step] === "main");
  const evalNow = recentEvents(c.t, 20).find((e) => ACTOR[e.step] === "eval");

  return (
    <section className="c-wrap" aria-label="Run progress">
      <RunBar c={c}>
        <ol className="c-stepper" aria-label="Claims by step">
          <li>
            <b>{count((s) => s === "found" || s === "searching" || s === "handed")}</b> with the main agent
          </li>
          <li>
            <b>{count((s) => s === "checking" || s === "sentback")}</b> being checked
          </li>
          <li>
            <b>{count((s) => s === "labelled")}</b> labelled
          </li>
        </ol>
      </RunBar>
      <div className="c-now">
        <div className="c-now-row">
          <span className="c-now-who">Main agent</span>
          <span>
            {c.done
              ? "Done"
              : mainNow
                ? `${mainNow.claim.company}: ${mainNow.caption}`
                : "Reading the first pricing page…"}
          </span>
        </div>
        <div className="c-now-row">
          <span className="c-now-who c-now-eval">Evaluator agent</span>
          <span>
            {c.done
              ? "Done"
              : evalNow
                ? `${evalNow.claim.company}: ${evalNow.caption}`
                : "Waiting for a claim"}
          </span>
        </div>
      </div>
      <LiveMatrix now={now} onOpen={d.setOpenId} pending={pendingCell} />
      {d.open ? <ClaimDetails claim={d.open} t={c.t} onClose={d.close} /> : null}
    </section>
  );
}

export const PROGRESS_VARIANTS = [
  { key: "A", name: "Two agents", Component: ProgressA },
  { key: "B", name: "Two lanes", Component: ProgressB },
  { key: "C", name: "Live matrix", Component: ProgressC },
];
