import { ArrowRight, CircleCheck, UserRound } from "lucide-react";
import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  answerCard,
  askFollowUp,
  type CheckIn,
  checkIn,
  type FollowUp,
  getReview,
  type Review,
  type ReviewCard,
} from "./api";
import { ReviewCards } from "./ReviewCards";
import { UnitPrices } from "./UnitPrices";

/** Unit prices open in US dollars (decided 2026-11-29). When the rates cannot be fetched they stay as the
 * pages show them, with a red warning under the dropdown. */
const DEFAULT_CURRENCY = "USD";

export interface ReviewApi {
  getReview: (runId: string, currency?: string | null) => Promise<Review>;
  checkIn: (runId: string, decision: string | null) => Promise<CheckIn>;
  askFollowUp: (runId: string, message: string, currency?: string | null) => Promise<FollowUp>;
  answerCard: (runId: string, cardId: string, sourceId: number | null) => Promise<ReviewCard>;
}

const realApi: ReviewApi = { getReview, checkIn, askFollowUp, answerCard };

interface Props {
  runId: string;
  onOpenRun: (runId: string) => void;
  /** Told after each card answer, so the evidence matrix can show the founder's pick. */
  onCardAnswered?: (card: ReviewCard) => void;
  api?: ReviewApi;
}

/** After a run: follow-up questions about its evidence, then the human checkpoint that ends it. */
export function RunReview({ runId, onOpenRun, onCardAnswered, api = realApi }: Props) {
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState<string | null>(null);
  // The currency unit prices and ranges are shown in; null: as the pages show them.
  const [currency, setCurrency] = useState<string | null>(DEFAULT_CURRENCY);

  // biome-ignore lint/correctness/useExhaustiveDependencies: another run starts empty, in the default currency.
  useEffect(() => {
    setReview(null);
    setCurrency(DEFAULT_CURRENCY);
  }, [runId]);

  useEffect(() => {
    let stop = false;
    api
      .getReview(runId, currency)
      .then((r) => {
        if (!stop) setReview(r);
      })
      .catch((e: Error) => {
        if (!stop) setError(e.message);
      });
    return () => {
      stop = true;
    };
  }, [runId, api, currency]);

  if (!review)
    return error ? (
      <p role="alert" className="text-sm text-destructive">
        {error}
      </p>
    ) : null;

  return (
    // Follow-ups on the left, the checkpoint in a side column that stays in view; stacked on a phone, the
    // checkpoint first.
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_380px] xl:gap-16">
      <div className="order-2 grid gap-10 lg:order-1">
        <ReviewCards
          cards={review.cards}
          signedOff={review.checkpoint !== null}
          onAnswer={async (card, sourceId) => {
            const saved = await api.answerCard(runId, card.id, sourceId);
            // The unit prices follow the pick, so read the review again.
            const fresh = await api.getReview(runId, currency);
            setReview(fresh);
            onCardAnswered?.(saved);
          }}
        />
        <UnitPrices
          groups={review.unit_prices}
          ranges={review.ranges}
          inCurrency={review.currency}
          currencies={review.currencies}
          onCurrency={setCurrency}
        />
        <FollowUps
          followups={review.followups}
          onAsk={async (message) => {
            const f = await api.askFollowUp(runId, message, currency);
            setReview((r) => (r ? { ...r, followups: [...r.followups, f] } : r));
          }}
          onOpenRun={onOpenRun}
        />
      </div>
      <aside className="order-1 lg:sticky lg:top-24 lg:order-2">
        <Checkpoint
          checkpoint={review.checkpoint}
          onCheckIn={async (decision) => {
            const c = await api.checkIn(runId, decision);
            setReview((r) => (r ? { ...r, checkpoint: c } : r));
          }}
        />
      </aside>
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

const scrollToMatrix = () =>
  document.querySelector('[aria-label="Evidence matrix"]')?.scrollIntoView({ behavior: "smooth" });

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

/** A numbered step in the open checkpoint. */
function Step({ n, children }: { n: number; children: ReactNode }) {
  return (
    <span className="flex gap-3">
      <span className="grid size-6 shrink-0 place-items-center rounded-full border border-white/45 font-mono text-xs">
        {n}
      </span>
      <span className="pt-0.5">{children}</span>
    </span>
  );
}

/** The human checkpoint. Open, it is the only cobalt panel in the app, so it cannot be missed; signed off,
 * it turns into a white receipt with a stamp. */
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
        className="relative grid animate-drop-in gap-4 overflow-hidden rounded-xl border border-line-strong bg-card p-6"
      >
        <div
          aria-hidden="true"
          className="absolute top-4 right-4 grid size-16 rotate-[-12deg] place-items-center rounded-full border-2 border-brand text-center font-mono text-[9px] leading-tight font-bold tracking-wider text-brand-ink"
        >
          SIGNED
          <br />
          OFF
        </div>
        <div className="grid gap-1 pr-20">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-ink-strong">
            <CircleCheck aria-hidden="true" className="size-5 text-brand" strokeWidth={2.25} />
            Human checkpoint
          </h2>
          <p className="text-[0.8125rem] text-muted-foreground">
            Reviewed{" "}
            <time dateTime={checkpoint.reviewed_at} className="font-mono text-xs">
              {when(checkpoint.reviewed_at)}
            </time>
            . The run has ended.
          </p>
        </div>
        <div className="grid gap-1 border-t border-border pt-4">
          <p className="text-xs text-muted-foreground">Your decision</p>
          {checkpoint.decision ? (
            <p className="font-semibold text-ink-strong">{checkpoint.decision}</p>
          ) : (
            <p className="text-muted-foreground">You reviewed the evidence without recording a decision.</p>
          )}
        </div>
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
      className="grid gap-5 rounded-xl bg-brand p-6 text-brand-foreground shadow-[0_16px_40px_-16px_color-mix(in_oklch,var(--brand)_70%,transparent)] [&_*:focus-visible]:outline-white"
    >
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <UserRound aria-hidden="true" className="size-5" strokeWidth={2.25} />
        Human checkpoint: your sign-off
      </h2>
      <ol className="grid gap-4">
        <li>
          <Step n={1}>
            Check the evidence matrix.{" "}
            <button
              type="button"
              onClick={scrollToMatrix}
              className="cursor-pointer text-brand-foreground underline decoration-current underline-offset-4"
            >
              Go to it
            </button>
          </Step>
        </li>
        <li className="grid gap-2">
          <Step n={2}>
            <label htmlFor="decision">Your decision (optional)</label>
          </Step>
          <Textarea
            id="decision"
            rows={3}
            maxLength={4000}
            value={decision}
            onChange={(e) => setDecision(e.target.value)}
            placeholder="Price per resolved ticket, because…"
            className="border-white/30 bg-white/[0.08] text-brand-foreground placeholder:text-brand-foreground/70 focus-visible:border-white/70 focus-visible:ring-white/25"
          />
        </li>
        <li className="grid gap-2">
          <Step n={3}>Sign off. The run ends here; the agent never suggests a price.</Step>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
            <Button
              type="button"
              disabled={busy}
              onClick={() => save(null)}
              className="h-10 bg-brand-foreground text-brand hover:bg-brand-foreground/90"
            >
              <CircleCheck aria-hidden="true" />
              I've reviewed this
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={busy || !decision.trim()}
              onClick={() => save(decision)}
              className="h-10 border-white/50 bg-transparent text-brand-foreground hover:bg-white/10 hover:text-brand-foreground disabled:opacity-60"
            >
              Save my decision
            </Button>
          </div>
        </li>
      </ol>
      {error ? (
        <p role="alert" className="text-xs text-red-100">
          {error}
        </p>
      ) : null}
    </section>
  );
}
