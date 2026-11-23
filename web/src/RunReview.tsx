import { ArrowRight, CircleCheck, UserRound } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { askFollowUp, type CheckIn, checkIn, type FollowUp, getReview, type Review } from "./api";
import { CheckpointAsideLayout, CheckpointBarLayout, currentVariant } from "./prototype/CheckpointVariants";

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

  if (!review)
    return error ? (
      <p role="alert" className="text-sm text-destructive">
        {error}
      </p>
    ) : null;

  const followUps = (
    <FollowUps
      followups={review.followups}
      onAsk={async (message) => {
        const f = await api.askFollowUp(runId, message);
        setReview((r) => (r ? { ...r, followups: [...r.followups, f] } : r));
      }}
      onOpenRun={onOpenRun}
    />
  );
  const onCheckIn = async (decision: string | null) => {
    const c = await api.checkIn(runId, decision);
    setReview((r) => (r ? { ...r, checkpoint: c } : r));
  };
  // PROTOTYPE (branch prototype-checkpoint): checkpoint variants by ?variant= in the hash.
  const variant = currentVariant();
  if (variant === "B")
    return <CheckpointBarLayout followUps={followUps} checkpoint={review.checkpoint} onCheckIn={onCheckIn} />;
  if (variant === "C")
    return (
      <CheckpointAsideLayout followUps={followUps} checkpoint={review.checkpoint} onCheckIn={onCheckIn} />
    );
  return (
    <div className="grid gap-10">
      {followUps}
      <Checkpoint checkpoint={review.checkpoint} onCheckIn={onCheckIn} />
    </div>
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
    <section aria-label="Follow-up questions" className="grid gap-4">
      <div className="grid gap-1">
        <h2 className="text-base font-semibold text-ink-strong">Follow-up questions</h2>
        <p className="text-xs text-muted-foreground">
          Answers come from the evidence above. Asking to add a competitor starts a new run.
        </p>
      </div>
      {followups.length > 0 ? (
        <ol className="grid divide-y divide-border border-y border-border">
          {followups.map((f) => (
            <li key={f.id} className="grid justify-items-start gap-1.5 py-4 animate-drop-in">
              <p className="flex items-start gap-2 font-medium text-ink-strong">
                <UserRound aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                {f.question}
              </p>
              <p className="max-w-[70ch] pl-6 text-foreground">
                {f.answer}
                {f.citations.map((c) => (
                  <span key={c} className="ml-1 font-mono text-xs tabular-nums text-muted-foreground">
                    [{c}]
                  </span>
                ))}
              </p>
              {f.new_run_id ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="ml-6"
                  onClick={() => onOpenRun(f.new_run_id as string)}
                >
                  Open the new run
                  <ArrowRight aria-hidden="true" />
                </Button>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
      <form className="grid gap-1.5" onSubmit={submit}>
        <label htmlFor="followup" className="text-xs font-medium text-muted-foreground">
          Ask about the evidence
        </label>
        <div className="flex gap-2">
          <Input
            id="followup"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Which competitors charge per seat?"
            maxLength={2000}
            className="flex-1"
          />
          <Button type="submit" variant="outline" disabled={busy || !message.trim()}>
            {busy ? "Thinking…" : "Ask"}
          </Button>
        </div>
      </form>
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </section>
  );
}

/** The human checkpoint. Open, it is the only inverted (ink) surface in the app, so it cannot be missed;
 * done, it turns into a white receipt with an ink border. */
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
  if (done) {
    return (
      <section
        aria-label="Human checkpoint"
        className="grid gap-3 rounded-lg border-2 border-ink-strong bg-background p-5 sm:p-6 animate-drop-in"
      >
        <div className="flex items-center gap-2">
          <CircleCheck aria-hidden="true" className="size-5 text-ink-strong" strokeWidth={2.25} />
          <h2 className="text-base font-semibold text-ink-strong">Human checkpoint</h2>
        </div>
        <p className="font-medium">
          Reviewed{" "}
          <time dateTime={checkpoint.reviewed_at} className="font-mono text-xs">
            {new Date(checkpoint.reviewed_at).toLocaleString()}
          </time>
          . The run has ended.
        </p>
        {checkpoint.decision ? (
          <p className="max-w-[70ch]">
            Your decision: <q className="font-semibold text-ink-strong">{checkpoint.decision}</q>
          </p>
        ) : (
          <p className="text-muted-foreground">You reviewed the evidence without recording a decision.</p>
        )}
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="w-fit"
          onClick={() => {
            setDecision(checkpoint.decision ?? "");
            setEditing(true);
          }}
        >
          Change my decision
        </Button>
      </section>
    );
  }

  return (
    <section
      aria-label="Human checkpoint"
      className="grid gap-4 rounded-lg bg-ink-strong p-5 text-primary-foreground [&_*:focus-visible]:outline-white shadow-[0_12px_32px_-12px_oklch(0_0_0/0.45)] sm:p-6"
    >
      <div className="flex items-center gap-2">
        <UserRound aria-hidden="true" className="size-5" strokeWidth={2.25} />
        <h2 className="text-base font-semibold">Human checkpoint: your review</h2>
      </div>
      <p className="max-w-[68ch] text-[0.9375rem] leading-relaxed text-primary-foreground/85">
        The run ends here. Check the evidence matrix, then press{" "}
        <strong className="text-primary-foreground">I've reviewed this</strong> or type your decision. The
        agent never suggests a price: the decision is yours.
      </p>
      <div className="grid gap-1.5">
        <label htmlFor="decision" className="text-xs font-medium text-primary-foreground/75">
          Your decision (optional)
        </label>
        <Textarea
          id="decision"
          rows={2}
          maxLength={4000}
          value={decision}
          onChange={(e) => setDecision(e.target.value)}
          placeholder="Price per resolved ticket, because…"
          className="border-white/25 bg-white/[0.06] text-primary-foreground placeholder:text-primary-foreground/60 focus-visible:border-white/60 focus-visible:ring-white/20"
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          disabled={busy}
          onClick={() => save(null)}
          className="bg-primary-foreground text-ink-strong hover:bg-primary-foreground/90"
        >
          <CircleCheck aria-hidden="true" />
          I've reviewed this
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={busy || !decision.trim()}
          onClick={() => save(decision)}
          className="border-white/40 bg-transparent text-primary-foreground hover:bg-white/10 hover:text-primary-foreground"
        >
          Save my decision
        </Button>
      </div>
      {error ? (
        <p role="alert" className="text-xs text-red-200">
          {error}
        </p>
      ) : null}
    </section>
  );
}
