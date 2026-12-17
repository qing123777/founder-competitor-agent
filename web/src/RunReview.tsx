import { ArrowRight, ShieldCheck, UserRound } from "lucide-react";
import { type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { SectionNumber } from "@/components/SectionBar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { AnswerText } from "./AnswerText";
import { AtAGlance } from "./AtAGlance";
import {
  answerCard,
  askFollowUp,
  type Claim,
  dismissCard,
  type FollowUp,
  getReview,
  getSavedPage,
  type Review,
  type ReviewCard,
} from "./api";
import { CitationPanel } from "./CitationPanel";
import { CompetitorPrices } from "./CompetitorPrices";
import { ReviewCards } from "./ReviewCards";
import { UnitPrices } from "./UnitPrices";
import { sharedUnits } from "./units";

/** Unit prices open in US dollars (decided 2026-11-29). When the rates cannot be fetched they stay as the
 * pages show them, with a red warning under the dropdown. */
const DEFAULT_CURRENCY = "USD";

/** "basic": prices, review cards and follow-ups; "advanced" adds the full evidence matrix. */
export type DetailLevel = "basic" | "advanced";

/** Where the browser remembers the founder's choice, like the matrix's filter. */
const DETAIL_KEY = "result-detail";

function readDetail(): DetailLevel {
  try {
    return localStorage.getItem(DETAIL_KEY) === "advanced" ? "advanced" : "basic";
  } catch {
    return "basic"; // storage blocked: start with prices only
  }
}

/** The finished page's detail level, remembered by the browser, and "See your results": it shows every fact
 * and then scrolls to the matrix, once the matrix is on the page. */
export function useResultDetail() {
  const [detail, setDetailState] = useState<DetailLevel>(readDetail);
  const [scrollAsked, setScrollAsked] = useState(0);
  const setDetail = useCallback((level: DetailLevel) => {
    setDetailState(level);
    try {
      localStorage.setItem(DETAIL_KEY, level);
    } catch {
      // storage blocked: the choice lasts for this page only
    }
  }, []);
  useEffect(() => {
    if (!scrollAsked) return;
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    document.getElementById("evidence-matrix")?.scrollIntoView({ behavior: still ? "auto" : "smooth" });
  }, [scrollAsked]);
  const seeEvidence = useCallback(() => {
    setDetail("advanced");
    setScrollAsked((n) => n + 1);
  }, [setDetail]);
  return { detail, setDetail, seeEvidence };
}

/** The two-way switch in the Unit prices header: prices only, or prices and every checked fact. */
export function DetailToggle({
  value,
  onChange,
}: {
  value: DetailLevel;
  onChange: (v: DetailLevel) => void;
}) {
  return (
    // As tall as the currency dropdown beside it.
    <fieldset className="flex h-9 items-stretch rounded-md border border-border bg-background p-0.5">
      <legend className="sr-only">Result detail</legend>
      {(["basic", "advanced"] as const).map((level) => (
        <button
          key={level}
          type="button"
          aria-pressed={value === level}
          onClick={() => onChange(level)}
          className={cn(
            "cursor-pointer rounded-[5px] px-2.5 text-xs whitespace-nowrap transition-colors",
            value === level
              ? "bg-brand-soft font-medium text-brand-ink"
              : "text-muted-foreground hover:bg-secondary hover:text-foreground",
          )}
        >
          {level === "basic" ? "Prices only" : "Prices + all facts"}
        </button>
      ))}
    </fieldset>
  );
}

export interface ReviewApi {
  getReview: (runId: string, currency?: string | null) => Promise<Review>;
  askFollowUp: (runId: string, message: string, currency?: string | null) => Promise<FollowUp>;
  answerCard: (runId: string, cardId: string, sourceId: number | null) => Promise<ReviewCard>;
  dismissCard: (runId: string, cardId: string) => Promise<ReviewCard>;
}

const realApi: ReviewApi = { getReview, askFollowUp, answerCard, dismissCard };

interface Props {
  runId: string;
  onOpenRun: (runId: string) => void;
  /** Told after each follow-up is answered, so the run's usage can be read again. */
  onFollowUp?: () => void;
  /** Told after each card answer, so the evidence matrix can show the founder's pick. */
  onCardAnswered?: (card: ReviewCard) => void;
  api?: ReviewApi;
  /** The run's claims: the prices per competitor, and the sources a citation opens. */
  claims?: Claim[];
  /** The confirmed competitors, in order, so one with no facts still has its block. */
  competitors?: string[];
  /** Loads a source's saved page; defaults to the API. */
  loadSavedPage?: (sourceId: number) => Promise<string>;
  /** The evidence matrix, shown under the market range and unit prices when the detail level asks for it. */
  evidence?: ReactNode;
  /** The detail level, when the page holds it (so "See your results" can switch it); else kept here. */
  detail?: DetailLevel;
  onDetail?: (level: DetailLevel) => void;
}

/** After a run: unit prices, evidence, judgment cards and evidence-grounded follow-up questions. */
export function RunReview({
  runId,
  onOpenRun,
  onFollowUp,
  onCardAnswered,
  api = realApi,
  claims = [],
  competitors = [],
  loadSavedPage,
  evidence,
  detail,
  onDetail,
}: Props) {
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState<string | null>(null);
  const own = useResultDetail();
  const detailLevel = detail ?? own.detail;
  const setDetailLevel = onDetail ?? own.setDetail;
  // The currency unit prices and ranges are shown in; null: as the pages show them.
  const [currency, setCurrency] = useState<string | null>(DEFAULT_CURRENCY);

  // biome-ignore lint/correctness/useExhaustiveDependencies: another run starts empty, in the default currency.
  useEffect(() => {
    setReview(null);
    setError(null);
    setCurrency(DEFAULT_CURRENCY);
  }, [runId]);

  useEffect(() => {
    let stop = false;
    setError(null);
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

  const toggle = <DetailToggle value={detailLevel} onChange={setDetailLevel} />;
  const savedPage = loadSavedPage ?? ((sourceId: number) => getSavedPage(runId, sourceId));
  // A unit's range and table are shown only when two or more competitors have a price in it (decided by the
  // owner 2026-12-15): a range of one company's prices compares nothing.
  const shared = review ? sharedUnits(review.unit_prices) : { groups: [], ranges: [] };
  const companyCount = new Set(claims.map((c) => c.company)).size;

  return (
    // What each competitor charges first: it is what the founder came for (decided by the owner).
    // Then the evidence, review cards and follow-ups. The competitor confirmation earlier in the workflow is
    // the human checkpoint; this page has no second sign-off step. The evidence keeps its place while the
    // review loads, so a citation panel opened meanwhile stays open.
    <div className="grid grid-cols-1 gap-10">
      {/* founder-view: the summary a founder reads first, from the facts and unit prices below. */}
      {review && claims.length > 0 ? (
        <AtAGlance
          claims={claims}
          competitors={competitors}
          groups={shared.groups}
          ranges={shared.ranges}
          loadSavedPage={savedPage}
        />
      ) : null}
      {claims.length > 0 ? (
        <CompetitorPrices
          claims={claims}
          competitors={competitors}
          loadSavedPage={savedPage}
          extra={toggle}
        />
      ) : (
        // No facts to show: the switch stands alone, so the full evidence stays one click away.
        <div className="flex justify-end">{toggle}</div>
      )}
      {review ? (
        shared.groups.length > 0 ? (
          <UnitPrices
            title="Compared by unit"
            intro="Where two or more competitors charge by the same unit: what one unit costs on each plan, worked out by code from the facts above."
            groups={shared.groups}
            ranges={shared.ranges}
            inCurrency={review.currency}
            currencies={review.currencies}
            onCurrency={setCurrency}
          />
        ) : companyCount > 1 ? (
          <p className="text-xs text-muted-foreground">
            No two competitors have a verified price in the same unit (per user, per seat…), so their prices
            are not ranked against each other.
          </p>
        ) : null
      ) : error ? null : (
        // The comparison takes a few seconds (currency rates, review cards): say so, not a blank page.
        <output className="flex items-center gap-2 text-sm text-muted-foreground">
          <span aria-hidden="true" className="size-2 rounded-full bg-brand motion-safe:animate-pulse" />
          Working out the unit prices…
        </output>
      )}
      {detailLevel === "advanced" ? evidence : null}
      {review ? (
        <div className="grid grid-cols-1 gap-10">
          <div>
            <ReviewCards
              cards={review.cards}
              onAnswer={async (card, sourceId) => {
                const saved = await api.answerCard(runId, card.id, sourceId);
                // The unit prices follow the pick, so read the review again.
                const fresh = await api.getReview(runId, currency);
                setReview(fresh);
                onCardAnswered?.(saved);
              }}
              onDismiss={async (card) => {
                const saved = await api.dismissCard(runId, card.id);
                // The unit prices count both values again, so read the review again.
                setReview(await api.getReview(runId, currency));
                onCardAnswered?.(saved);
              }}
            />
          </div>
          <div>
            <FollowUps
              followups={review.followups}
              claims={claims}
              loadSavedPage={savedPage}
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
    <section id="follow-up" aria-label="Follow-up questions" className="grid scroll-mt-36 gap-4">
      <div className="grid gap-1">
        <h2 className="flex items-center gap-2.5 text-xl font-semibold tracking-tight text-ink-strong">
          <SectionNumber id="follow-up" />
          Follow-up questions
        </h2>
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
        {/* Not shown: the heading and the box's example question say it. Screen readers still read it. */}
        <label htmlFor="followup" className="sr-only">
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
