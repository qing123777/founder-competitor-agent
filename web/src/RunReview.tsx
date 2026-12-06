import { ArrowRight, CircleCheck, ShieldCheck, UserRound } from "lucide-react";
import { type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { AnswerText } from "./AnswerText";
import {
  answerCard,
  askFollowUp,
  type CheckIn,
  type Claim,
  checkIn,
  type FollowUp,
  getReview,
  getSavedPage,
  type Review,
  type ReviewCard,
} from "./api";
import { CitationPanel } from "./CitationPanel";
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
  /** Told after each follow-up is answered, so the run's usage can be read again. */
  onFollowUp?: () => void;
  /** Told after each card answer, so the evidence matrix can show the founder's pick. */
  onCardAnswered?: (card: ReviewCard) => void;
  api?: ReviewApi;
  /** The run's claims, so a citation in a follow-up answer opens its source. */
  claims?: Claim[];
  /** Loads a source's saved page; defaults to the API. */
  loadSavedPage?: (sourceId: number) => Promise<string>;
  /** The evidence matrix, shown under the market range and unit prices. */
  evidence?: ReactNode;
}

/** After a run: follow-up questions about its evidence, then the human checkpoint that ends it. */
export function RunReview({
  runId,
  onOpenRun,
  onFollowUp,
  onCardAnswered,
  api = realApi,
  claims = [],
  loadSavedPage,
  evidence,
}: Props) {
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

  return (
    // The market range and unit prices first: they are the number the founder came for (decided by the owner).
    // Then the evidence, then the review cards and follow-ups beside the checkpoint, which stays in view. On a
    // phone the checkpoint comes after the cards, so nobody signs off before seeing the evidence. The evidence
    // keeps its place while the review loads, so a citation panel opened meanwhile stays open.
    <div className="grid grid-cols-1 gap-10">
      {review ? (
        <UnitPrices
          groups={review.unit_prices}
          ranges={review.ranges}
          inCurrency={review.currency}
          currencies={review.currencies}
          onCurrency={setCurrency}
        />
      ) : null}
      {evidence}
      {review ? (
        <div className="grid grid-cols-1 items-start gap-10 lg:grid-cols-[minmax(0,1fr)_380px] lg:grid-rows-[auto_1fr] xl:gap-x-16">
          <div className="lg:col-start-1">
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
          </div>
          <aside className="lg:sticky lg:top-24 lg:col-start-2 lg:row-span-2 lg:row-start-1">
            <Checkpoint
              checkpoint={review.checkpoint}
              onCheckIn={async (decision) => {
                const c = await api.checkIn(runId, decision);
                setReview((r) => (r ? { ...r, checkpoint: c } : r));
              }}
            />
          </aside>
          <div className="lg:col-start-1">
            <FollowUps
              followups={review.followups}
              claims={claims}
              loadSavedPage={loadSavedPage ?? ((sourceId) => getSavedPage(runId, sourceId))}
              ask={(message) => api.askFollowUp(runId, message, currency)}
              onAnswered={(f) => {
                setReview((r) => (r ? { ...r, followups: [...r.followups, f] } : r));
                onFollowUp?.();
              }}
              onOpenRun={onOpenRun}
            />
          </div>
        </div>
      ) : error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function FollowUps({
  followups,
  claims,
  loadSavedPage,
  ask,
  onAnswered,
  onOpenRun,
}: {
  followups: FollowUp[];
  claims: Claim[];
  loadSavedPage: (sourceId: number) => Promise<string>;
  ask: (message: string) => Promise<FollowUp>;
  /** Adds the answered follow-up to the list. */
  onAnswered: (f: FollowUp) => void;
  onOpenRun: (runId: string) => void;
}) {
  // The open citation, as the follow-up it was clicked in and its number; the side panel shows its claim.
  const [open, setOpen] = useState<{ followUp: string; n: number } | null>(null);
  const opener = useRef<HTMLButtonElement | null>(null);
  const claimFor = (n: number) => claims.find((c) => c.citation === n);
  const openClaim = open ? claimFor(open.n) : undefined;
  const close = useCallback(() => {
    setOpen(null);
    opener.current?.focus();
  }, []);
  const [message, setMessage] = useState("");
  // The question waiting for its answer, which the server writes and checks in full before sending (#42).
  const [asking, setAsking] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Answers that arrived on this page are typed out; those loaded with the run show at once.
  const [typed, setTyped] = useState<Set<string>>(() => new Set());
  // What screen readers hear: the wait, then the whole answer once.
  const [said, setSaid] = useState("");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const question = message.trim();
    if (!question) return;
    setAsking(question);
    setError(null);
    setSaid(WRITING);
    try {
      const f = await ask(question);
      // Marked before it enters the list, in the same render, so it mounts typing.
      setTyped((t) => new Set(t).add(f.id));
      onAnswered(f);
      setSaid(`Answer: ${spoken(f.answer)}`);
      setMessage("");
    } catch (err) {
      setSaid("");
      setError((err as Error).message);
    } finally {
      setAsking(null);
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
      {followups.length > 0 || asking ? (
        <ol className="grid divide-y divide-border border-y border-border">
          {followups.map((f) => (
            <li
              key={f.id}
              className={cn("grid justify-items-start gap-1.5 py-4", !typed.has(f.id) && "animate-drop-in")}
            >
              <Question text={f.question} />
              <div className="grid justify-items-start gap-2 pl-6">
                <Answer
                  followUp={f}
                  typing={typed.has(f.id)}
                  openCitation={open?.followUp === f.id ? open.n : null}
                  canOpen={(n) => claimFor(n) !== undefined}
                  onOpen={(n, button) => {
                    opener.current = button;
                    setOpen({ followUp: f.id, n });
                  }}
                />
              </div>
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
          {asking ? (
            <li className="grid justify-items-start gap-1.5 py-4 animate-drop-in">
              <Question text={asking} />
              <p className="flex items-center gap-2 pl-6 text-[0.8125rem] text-muted-foreground">
                <span aria-hidden="true" className="flex items-center gap-1">
                  <span className="typing-dot size-1.5 rounded-full bg-brand" />
                  <span className="typing-dot size-1.5 rounded-full bg-brand" />
                  <span className="typing-dot size-1.5 rounded-full bg-brand" />
                </span>
                {WRITING}
              </p>
            </li>
          ) : null}
        </ol>
      ) : null}
      <output aria-live="polite" className="sr-only">
        {said}
      </output>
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
          <Button type="submit" variant="outline" disabled={asking !== null || !message.trim()}>
            Ask
          </Button>
        </div>
      </form>
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
      {openClaim ? <CitationPanel claim={openClaim} loadSavedPage={loadSavedPage} onClose={close} /> : null}
    </section>
  );
}

const WRITING = "Writing and checking the answer…";
/** How long each word of a new answer takes to appear (#42). */
export const WORD_MS = 28;

/** An answer as a screen reader should hear it: its words and table cells, without markdown's marks. */
function spoken(markdown: string): string {
  return markdown
    .split("\n")
    .filter((line) => !/^\s*\|?\s*:?-{3,}/.test(line)) // a table's divider row
    .map((line) =>
      line
        .trim()
        .replace(/^[-*+]\s+/, "")
        .replace(/^\||\|$/g, "")
        .split("|")
        .map((cell) => cell.trim())
        .filter(Boolean)
        .join(", "),
    )
    .join(" ")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1") // a link: its text
    .replace(/[*_`#>]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

const Question = ({ text }: { text: string }) => (
  <p className="flex items-start gap-2 font-medium text-ink-strong">
    <UserRound aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
    {text}
  </p>
);

const stillPreferred = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

/** A follow-up's answer. One that just arrived is typed out word by word: it is drawn once with each word in a
 * `data-w` span, hidden until a timer marks it `data-on`, so the markdown is parsed once and not on every word.
 * It is hidden from screen readers until whole (they hear it once, from the status line), then drawn plainly.
 * Answers loaded with the run, and every answer under reduced motion, show at once. A model's answer passed the
 * no-price check before it was sent, so it ends with a tag saying so; the no-price pointer that replaced one
 * does not. */
function Answer({
  followUp: f,
  typing,
  openCitation,
  canOpen,
  onOpen,
}: {
  followUp: FollowUp;
  typing: boolean;
  openCitation: number | null;
  canOpen: (n: number) => boolean;
  onOpen: (n: number, opener: HTMLButtonElement) => void;
}) {
  const [done, setDone] = useState(() => !typing || stillPreferred());
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (done || !box.current) return;
    const words = [...box.current.querySelectorAll("[data-w]")];
    let next = 0;
    const id = setInterval(() => {
      if (next >= words.length) {
        clearInterval(id);
        setDone(true);
        return;
      }
      words[next].setAttribute("data-on", "");
      next += 1;
    }, WORD_MS);
    return () => clearInterval(id);
  }, [done]);

  return (
    <>
      <div ref={box} data-typing={done ? undefined : ""} aria-hidden={done ? undefined : true}>
        <AnswerText
          text={f.answer}
          citations={f.citations}
          typing={!done}
          openCitation={openCitation}
          canOpen={canOpen}
          onOpen={onOpen}
        />
      </div>
      {done && f.kind === "answer" ? (
        <span className="inline-flex items-center gap-1 rounded-[4px] border border-border px-1.5 py-0.5 text-[0.6875rem] text-muted-foreground animate-swap-in">
          <ShieldCheck aria-hidden="true" className="size-3" />
          Checked: no price advice
        </span>
      ) : null}
    </>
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
            // A sunken field. Measured 2026-12-06: --brand and --brand-foreground converted oklch → sRGB (OKLab
            // matrices), alpha-composited in sRGB (black 15% over the cobalt panel = #1248b0; placeholder 75%
            // over that = #c0cfeb), then the WCAG 2 relative-luminance formula: placeholder 5.20:1, typed text 7.95:1.
            className="border-white/40 bg-black/15 text-brand-foreground placeholder:text-brand-foreground/75 focus-visible:border-white/70 focus-visible:ring-white/25"
          />
        </li>
        <li className="grid gap-2">
          <Step n={3}>Sign off. The run ends here; the agent never suggests a price.</Step>
          {/* One sign-off action: it saves the decision when one is typed, so the text is never lost. */}
          <Button
            type="button"
            disabled={busy}
            onClick={() => save(decision.trim() || null)}
            className="h-10 bg-brand-foreground text-brand hover:bg-brand-foreground/90 disabled:opacity-100"
          >
            <CircleCheck aria-hidden="true" />
            {busy ? "Signing off…" : "I've reviewed this"}
          </Button>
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
