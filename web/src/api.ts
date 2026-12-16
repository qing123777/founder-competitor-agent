export type Label = "verified" | "company-claimed" | "outdated" | "conflicting" | "unknown";
export type ClaimKind = "price" | "included" | "basic";
/** What kind of thing an `included` claim is: a number (usage, free quota, seat limit) or a key feature. */
export type Inclusion = "usage" | "free quota" | "seats" | "feature";

/** What the evaluator agent's support check found. */
export interface SupportCheckResult {
  quote_found: boolean;
  numbers_match: boolean | null;
  nli_score: number | null;
  /** The value is written word for word in the quote, so no NLI model was asked. Missing on older runs. */
  value_in_quote?: boolean | null;
}

export type SourceType = "official" | "third-party" | "archived copy";
export type AccessState = "readable" | "javascript only" | "blocked" | "contact sales" | "unreachable";

/** The page a claim's citation points to. */
export interface Source {
  id: number;
  url: string;
  source_type: SourceType;
  access_state: AccessState;
  /** ISO time the agent read the page. */
  read_at: string;
  /** The date the page says it was updated (an archived copy: the day it was taken); null when none. */
  page_date?: string | null;
  has_saved_page: boolean;
}

export interface Claim {
  id: string;
  company: string;
  plan: string;
  kind: ClaimKind;
  /** Set on an `included` claim only. */
  inclusion?: Inclusion | null;
  value_text: string;
  /** A price's figure, currency (a code or the page's symbol), unit and billing, as the main agent read them. */
  amount?: string | null;
  currency?: string | null;
  unit?: string | null;
  billing?: "monthly" | "annual" | "one-off" | null;
  quote: string;
  /** Empty while the evaluator agent is still checking the claim. */
  label: Label | null;
  reason: string | null;
  citation: number;
  /** On an outdated claim: the id of the claim that replaces it. */
  replaced_by?: string | null;
  /** On a conflicting claim: the source the founder picked on its review card, or null (left in doubt). */
  founder_pick?: number | null;
  /** On a conflicting claim: the founder said on its review card that both values are right. */
  founder_dismissed?: boolean | null;
  support_check: SupportCheckResult | null;
  /** Search rounds the claim used, the page it came from included. */
  rounds_used?: number;
  source: Source;
}

/** Tag kinds: what a company does, its customer type, its pricing unit. */
export type TagKind = "does" | "customer" | "pricing_unit";

export interface Tag {
  kind: TagKind;
  value: string;
}

/** One competitor the main agent proposed, ranked by the tags it shares with the founder's product. */
export interface ProposedCompetitor {
  name: string;
  /** Every candidate is found by web search; its tags are the model's reading, not checked. */
  origin: "web search";
  website: string;
  pricing_url: string;
  what_it_does: string;
  tags: Tag[];
  /** The tags it shares with the founder's product: why it was picked. */
  overlap: Tag[];
  /** Proposal-time link preflight; old runs may not have either field. */
  access_state?: AccessState;
  access_reason?: string | null;
}

export interface Proposal {
  product_tags: Tag[];
  /** The three highest-ranked candidates shown first. */
  competitors: ProposedCompetitor[];
  /** More already-ranked candidates. Revealing these performs no new search. */
  alternatives?: ProposedCompetitor[];
  /** Candidates retained for transparency but excluded from the confirmable list because their links failed. */
  blocked_candidates?: ProposedCompetitor[];
  /** State of the optional, one-time web-and-model search for another candidate pool. */
  search_expansion_status?: "idle" | "running" | "done" | "error";
  search_expansion_error?: string | null;
  search_expansion_count?: number;
  search_expansion_added?: number;
  /** Set when no competitor could be proposed. */
  note: string | null;
  /** When the proposal was ready (ISO time): ends the page's "Finding competitors" time. */
  proposed_at?: string;
  /** The product is not an AI agent: the note says so, and the page offers no competitor hunt. */
  outside_scope?: boolean;
}

/** A competitor the founder confirms: as proposed, or added by hand. */
export interface CompetitorChoice {
  name: string;
  pricing_url: string;
}

/** A direction question an agent waits on: click an option, or type another answer ("Other"). */
export interface PendingQuestion {
  id: number;
  question: string;
  options: string[];
  asked_by: "main agent" | "evaluator agent";
}

export interface Run {
  id: string;
  /** proposing: the main agent is choosing competitors. awaiting_confirmation: the founder confirms them. */
  status: "proposing" | "awaiting_confirmation" | "running" | "done" | "failed";
  product_description: string;
  error: string | null;
  /** When the run started (ISO time): the page's elapsed timer counts from here. */
  started_at: string;
  /** When the run ended (ISO time); null while it runs. */
  finished_at?: string | null;
  claims: Claim[];
  proposal?: Proposal | null;
  /** The competitors the founder confirmed, in the order the price search reads them. */
  competitors?: CompetitorChoice[];
  /** Set while an agent waits for the founder's answer. */
  pending_question?: PendingQuestion | null;
  /** What the run used so far (#43); its follow-ups' model calls count too. */
  usage?: RunUsage;
}

/** One run's usage: model requests and tokens per model, tool calls per tool, calls to outside services. */
export interface RunUsage {
  models: { name: string; calls: number; input_tokens: number; output_tokens: number }[];
  tools: { name: string; calls: number }[];
  services: {
    searches: number;
    pages: number;
    scrapfly: number;
    wayback: number;
    nli: number;
    rates: number;
  };
  /** The run started before usage was counted, so only its later follow-ups are in these numbers. */
  partial?: boolean;
}

/** A step an agent takes with a claim: found by the main agent, handed to the evaluator agent, checked,
 * sent back to the main agent, labelled. */
export type ProgressStep = "found" | "handed" | "checking" | "sentback" | "labelled";

/** One live progress event, streamed from `/api/runs/{id}/progress`. */
export interface ProgressEvent {
  id: number;
  claim_id: string;
  step: ProgressStep;
  /** Which agent holds the claim after this step; null once it is labelled. */
  agent: "main" | "evaluator" | null;
  /** A plain sentence for the founder, such as "Found a price: $49 / seat". */
  caption: string;
  /** Set on a labelled event. */
  label: Label | null;
  /** The competitor the claim belongs to (its company), when known (#41). */
  competitor?: string | null;
  at: string;
}

/** One step of the main agent with no claim: a tool call while it proposes competitors (#32), or while it
 * searches and checks one competitor's prices (#41), when `competitor` names that competitor. Opening and
 * reading a competitor's pricing page are steps too. Each step streams twice, as it starts and as it ends
 * (done, or failed when the tool answered an error), with the same `tool_call` number, unique in the run. Its
 * `caption` says what the step does in plain words, such as "Reading tidio.com/pricing". */
export type AgentStepEvent = Omit<ProgressEvent, "claim_id" | "step" | "agent" | "label"> & {
  claim_id: null;
  /** Null on `competitor_done`, which is no tool call. */
  tool_call: number | null;
  /** `competitor_done`: that competitor's search has ended; its caption says how ("Done", or "Not checked:
   * " and why). */
  step: "tool_start" | "tool_done" | "tool_failed" | "competitor_done";
  agent: "main";
  label: null;
};

export const progressUrl = (runId: string) => `/api/runs/${runId}/progress`;

/** Start a run from the founder's description; the main agent proposes competitors first. */
export async function startRun(productDescription: string): Promise<string> {
  const res = await fetch("/api/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ product_description: productDescription }),
  });
  await throwIfLimited(res);
  if (!res.ok) throw new Error(`Could not start the run (${res.status}).`);
  return (await res.json()).id;
}

/** The hosted demo's limits (#16: runs per visitor a day, follow-ups per run) answer 429 with the reason in
 * words to show. */
async function throwIfLimited(res: Response): Promise<void> {
  if (res.status !== 429) return;
  const detail = (await res.json().catch(() => null))?.detail;
  throw new Error(typeof detail === "string" ? detail : "This demo's daily limit is reached.");
}

/** Confirm the competitor list (as proposed or edited); the price search starts. */
export async function confirmCompetitors(runId: string, competitors: CompetitorChoice[]): Promise<void> {
  const res = await fetch(`/api/runs/${runId}/competitors`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ competitors }),
  });
  if (!res.ok) throw await refusal(res, `Could not confirm the competitors (${res.status}).`);
}

/** Run one real additional search before confirmation, returning the proposal with its new candidates. */
export async function searchMoreCompetitors(runId: string): Promise<Proposal> {
  const res = await fetch(`/api/runs/${runId}/competitors/search`, { method: "POST" });
  if (!res.ok) throw await refusal(res, `Could not search for more competitors (${res.status}).`);
  const run: Run = await res.json();
  if (!run.proposal) throw new Error("The additional search returned no competitor proposal.");
  return run.proposal;
}

/** Answer the direction question an agent waits on; `other` is true for typed text. */
export async function answerQuestion(
  runId: string,
  questionId: number,
  answer: string,
  other: boolean,
): Promise<void> {
  const res = await fetch(`/api/runs/${runId}/questions/${questionId}/answer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answer, other }),
  });
  if (!res.ok) throw await refusal(res, `Could not send your answer (${res.status}).`);
}

/** The cleaned text of a source's saved page. */
export async function getSavedPage(runId: string, sourceId: number): Promise<string> {
  const res = await fetch(`/api/runs/${runId}/sources/${sourceId}/page`);
  if (!res.ok) throw new Error(`Could not load the saved page (${res.status}).`);
  return (await res.json()).text;
}

/** A run that goes on by itself, so a page checks it again: not ended, and not waiting for the founder. */
export function isLive(status: Run["status"]): boolean {
  return status === "proposing" || status === "running";
}

export function isEnded(status: Run["status"]): boolean {
  return status === "done" || status === "failed";
}

/** One run in the run history (#33): this browser's runs only. */
export interface RunSummary {
  id: string;
  product_description: string;
  status: Run["status"];
  /** The proposal ended immediately because the described product is not an AI agent. */
  outside_scope?: boolean;
  /** ISO time the run started. */
  created_at: string;
}

export async function listRuns(): Promise<RunSummary[]> {
  const res = await fetch("/api/runs");
  if (!res.ok) throw new Error(`Could not load your runs (${res.status}).`);
  return (await res.json()).runs;
}

/** A request the server answered with an error status. */
export class ApiError extends Error {
  status: number;
  /** The message is the server's own words for the founder (its `detail`), not a status code. */
  plain: boolean;
  constructor(message: string, status: number, plain = false) {
    super(message);
    this.status = status;
    this.plain = plain;
  }
}

/** A refused request as an ApiError: the server's `detail` when it gave one in words, else `fallback`. */
async function refusal(res: Response, fallback: string): Promise<ApiError> {
  const detail = (await res.json().catch(() => null))?.detail;
  return typeof detail === "string"
    ? new ApiError(detail, res.status, true)
    : new ApiError(fallback, res.status);
}

/** What to show when an action fails: the server's own words when it gave them, else `plain` (the network
 * dropped, the server crashed, or anything unexpected). */
export const plainError = (err: unknown, plain: string) =>
  err instanceof ApiError && err.plain ? err.message : plain;

export async function getRun(id: string): Promise<Run> {
  const res = await fetch(`/api/runs/${id}`);
  if (!res.ok) throw new ApiError(`Could not load the run (${res.status}).`, res.status);
  return res.json();
}

/** A legacy final-review receipt retained in older runs and the backward-compatible API. */
export interface CheckIn {
  decision: string | null;
  reviewed_at: string;
}

export interface FollowUp {
  id: string;
  question: string;
  /** answer: from the evidence; new_run: needs new search; no_price: asked for a price, pointed to the evidence. */
  kind: "answer" | "new_run" | "off_topic" | "no_price";
  answer: string;
  citations: number[];
  new_run_id: string | null;
}

/** What one unit costs on one plan, worked out by code. `low` and `high` differ when sources conflict; both
 * are null, with the reason in `unknown`, when it cannot be worked out. */
export interface UnitPrice {
  company: string;
  plan: string;
  currency: string | null;
  low: string | null;
  high: string | null;
  working: string | null;
  claim_ids: string[];
  citations: number[];
  unknown: string | null;
  /** Read in another currency: the unit price as worked out from the page, before conversion. */
  original?: { currency: string | null; low: string | null; high: string | null };
  /** Read in another currency: why this unit price stayed in its own currency. */
  note?: string;
}

export interface UnitPriceGroup {
  unit: string;
  prices: UnitPrice[];
}

/** One pricing unit's market price range: the lowest and highest known unit prices, how many competitors
 * those are, and each plan left out of the range, with the reason. */
export interface MarketRange {
  unit: string;
  currency: string | null;
  low: string | null;
  high: string | null;
  known: number;
  total: number;
  unknown: { company: string; plan: string; reason: string }[];
}

/** One source of a review card: what that page says. */
export interface CardSide {
  source_id: number;
  claim_ids: string[];
  value_text: string;
  quote: string;
  url: string;
  page_date: string | null;
  citation: number;
}

/** A fact official pages disagree on. `answer` is the source the founder trusts, or null (left in doubt). */
export interface ReviewCard {
  id: string;
  company: string;
  plan: string;
  kind: ClaimKind;
  inclusion: Inclusion | null;
  unit: string | null;
  sides: CardSide[];
  answer: number | null;
  /** The founder said the values do not conflict: both are right (ADR 0009). */
  dismissed: boolean;
}

/** The currency unit prices and ranges are shown in: the rates used (source code -> rate), their day and
 * their source. `note` says why nothing was converted, when the rate service failed. */
export interface ShownCurrency {
  code: string;
  date: string | null;
  source: string;
  rates: Record<string, string>;
  note: string | null;
}

export interface Review {
  checkpoint: CheckIn | null;
  followups: FollowUp[];
  unit_prices: UnitPriceGroup[];
  ranges: MarketRange[];
  cards: ReviewCard[];
  /** Null: prices as the pages show them. */
  currency: ShownCurrency | null;
  /** The currencies the founder can pick. */
  currencies: string[];
}

export async function getReview(runId: string, currency?: string | null): Promise<Review> {
  const query = currency ? `?currency=${encodeURIComponent(currency)}` : "";
  const res = await fetch(`/api/runs/${runId}/review${query}`);
  if (!res.ok) throw new Error(`Could not load the review (${res.status}).`);
  return res.json();
}

export async function answerCard(
  runId: string,
  cardId: string,
  sourceId: number | null,
): Promise<ReviewCard> {
  const res = await fetch(`/api/runs/${runId}/cards/${cardId}/answer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_id: sourceId }),
  });
  if (!res.ok) throw new Error(`Could not save your answer (${res.status}).`);
  return res.json();
}

/** "Not a real conflict: both values are right" on a review card. Picking a side or leaving it in doubt
 * (`answerCard`) clears it. */
export async function dismissCard(runId: string, cardId: string): Promise<ReviewCard> {
  const res = await fetch(`/api/runs/${runId}/cards/${cardId}/answer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_id: null, dismissed: true }),
  });
  if (!res.ok) throw new Error(`Could not save your answer (${res.status}).`);
  return res.json();
}

export async function checkIn(runId: string, decision: string | null): Promise<CheckIn> {
  const res = await fetch(`/api/runs/${runId}/checkpoint`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision }),
  });
  if (!res.ok) throw new Error(`Could not save your review (${res.status}).`);
  return res.json();
}

/** `currency`: the one the founder reads unit prices in, so the reply may quote them (#38). */
export async function askFollowUp(
  runId: string,
  message: string,
  currency?: string | null,
): Promise<FollowUp> {
  const res = await fetch(`/api/runs/${runId}/followups`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, currency: currency ?? null }),
  });
  await throwIfLimited(res);
  if (!res.ok) throw new Error(`Could not send your question (${res.status}).`);
  return res.json();
}
