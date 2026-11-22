import { type FormEvent, useEffect, useState } from "react";
import { askFollowUp, type CheckIn, checkIn, type FollowUp, getReview, type Review } from "./api";

export interface ReviewApi {
  getReview: (runId: string) => Promise<Review>;
  checkIn: (runId: string, decision: string | null) => Promise<CheckIn>;
  askFollowUp: (runId: string, message: string) => Promise<FollowUp>;
}

const realApi: ReviewApi = { getReview, checkIn, askFollowUp };

interface Props {
  runId: string;
  onOpenRun: (runId: string) => void;
  api?: ReviewApi;
}

/** After a run: follow-up questions about its evidence, then the human checkpoint that ends it. */
export function RunReview({ runId, onOpenRun, api = realApi }: Props) {
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stop = false;
    setReview(null);
    api
      .getReview(runId)
      .then((r) => {
        if (!stop) setReview(r);
      })
      .catch((e: Error) => {
        if (!stop) setError(e.message);
      });
    return () => {
      stop = true;
    };
  }, [runId, api]);

  if (!review) return error ? <p role="alert">{error}</p> : null;

  return (
    <>
      <FollowUps
        followups={review.followups}
        onAsk={async (message) => {
          const f = await api.askFollowUp(runId, message);
          setReview((r) => (r ? { ...r, followups: [...r.followups, f] } : r));
        }}
        onOpenRun={onOpenRun}
      />
      <Checkpoint
        checkpoint={review.checkpoint}
        onCheckIn={async (decision) => {
          const c = await api.checkIn(runId, decision);
          setReview((r) => (r ? { ...r, checkpoint: c } : r));
        }}
      />
    </>
  );
}

function FollowUps({
  followups,
  onAsk,
  onOpenRun,
}: {
  followups: FollowUp[];
  onAsk: (message: string) => Promise<void>;
  onOpenRun: (runId: string) => void;
}) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!message.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await onAsk(message.trim());
      setMessage("");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label="Follow-up questions" className="followups">
      <h2>Follow-up questions</h2>
      <p className="muted">
        Answers come from the evidence above. Asking to add a competitor starts a new run.
      </p>
      {followups.length > 0 ? (
        <ol className="thread">
          {followups.map((f) => (
            <li key={f.id}>
              <p className="question">{f.question}</p>
              <p className="answer">
                {f.answer}
                {f.citations.map((c) => (
                  <span key={c} className="cite-ref">
                    [{c}]
                  </span>
                ))}
              </p>
              {f.new_run_id ? (
                <button type="button" className="secondary" onClick={() => onOpenRun(f.new_run_id as string)}>
                  Open the new run
                </button>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
      <form className="ask" onSubmit={submit}>
        <label htmlFor="followup">Ask about the evidence</label>
        <div className="ask-row">
          <input
            id="followup"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Which competitors charge per seat?"
            maxLength={2000}
          />
          <button type="submit" className="secondary" disabled={busy || !message.trim()}>
            {busy ? "Thinking…" : "Ask"}
          </button>
        </div>
      </form>
      {error ? <p role="alert">{error}</p> : null}
    </section>
  );
}

function Checkpoint({
  checkpoint,
  onCheckIn,
}: {
  checkpoint: CheckIn | null;
  onCheckIn: (decision: string | null) => Promise<void>;
}) {
  const [decision, setDecision] = useState("");
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async (value: string | null) => {
    setBusy(true);
    setError(null);
    try {
      await onCheckIn(value);
      setEditing(false);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const done = checkpoint && !editing;
  return (
    <section aria-label="Human checkpoint" className={`checkpoint ${done ? "checkpoint-done" : ""}`}>
      <h2>Human checkpoint: your review</h2>
      {done ? (
        <div>
          <p className="checkpoint-state">
            Reviewed {new Date(checkpoint.reviewed_at).toLocaleString()}. The run has ended.
          </p>
          {checkpoint.decision ? (
            <p>
              Your decision: <q>{checkpoint.decision}</q>
            </p>
          ) : (
            <p className="muted">You reviewed the evidence without recording a decision.</p>
          )}
          <button
            type="button"
            className="secondary"
            onClick={() => {
              setDecision(checkpoint.decision ?? "");
              setEditing(true);
            }}
          >
            Change my decision
          </button>
        </div>
      ) : (
        <>
          <p>
            The run ends here. Check the evidence matrix, then press <strong>I've reviewed this</strong> or
            type your decision. The agent never suggests a price: the decision is yours.
          </p>
          <label htmlFor="decision">Your decision (optional)</label>
          <textarea
            id="decision"
            rows={2}
            maxLength={4000}
            value={decision}
            onChange={(e) => setDecision(e.target.value)}
            placeholder="Price per resolved ticket, because…"
          />
          <div className="checkpoint-actions">
            <button type="button" disabled={busy} onClick={() => save(null)}>
              I've reviewed this
            </button>
            <button
              type="button"
              className="secondary"
              disabled={busy || !decision.trim()}
              onClick={() => save(decision)}
            >
              Save my decision
            </button>
          </div>
          {error ? <p role="alert">{error}</p> : null}
        </>
      )}
    </section>
  );
}
