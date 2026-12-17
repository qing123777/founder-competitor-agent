import { type FormEvent, useEffect, useRef, useState } from "react";
import { Composer } from "@/components/Composer";
import { PagePager } from "@/components/PagePager";
import {
  CHECK_SECTIONS,
  CHOICE_SECTIONS,
  RESULT_SECTIONS,
  SectionBar,
  SectionNumber,
  SectionNumbers,
} from "@/components/SectionBar";
import { PageWidth, Shell } from "@/components/Shell";
import { type Stage, StageTrack } from "@/components/StageTrack";
import { StartIntro } from "@/components/StartIntro";
import { DesignPreview } from "@/design-preview/DesignPreview";
import {
  answerQuestion,
  type CompetitorChoice,
  confirmCompetitors,
  isEnded,
  searchMoreCompetitors,
  startRun,
} from "./api";
import { CheckRecord } from "./CheckRecord";
import { CompetitorProposal } from "./CompetitorProposal";
import { DirectionQuestion } from "./DirectionQuestion";
import { EvidenceSection } from "./EvidenceMatrix";
import { ProposalSteps } from "./ProposalSteps";
import { searchStartedAt } from "./pipeline";
import { RunFailed } from "./RunFailed";
import { RUN_STATUS_CHANGED, RunHistory } from "./RunHistory";
import { clock, RunProgress } from "./RunProgress";
import { RunReview, useResultDetail } from "./RunReview";
import { hasUsage, RunUsage } from "./RunUsage";
import { useRun } from "./useRun";
import { useRunProgress } from "./useRunProgress";

const PREVIEW = "#/design-preview";
const RUN_PREFIX = "#/runs/";

function useHash(): string {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const onChange = () => setHash(window.location.hash);
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return hash;
}

export function App() {
  const hash = useHash();
  const page = hash.startsWith(PREVIEW) ? "preview" : "run";
  // The run is in the address, so a reload during a run shows it again; a finished run's page follows it
  // (#/runs/<id>/1, 2 or 3; without one, its results).
  const [runId, pageText] = hash.startsWith(RUN_PREFIX)
    ? (hash.slice(RUN_PREFIX.length).split("/") as [string, string | undefined])
    : [null, undefined];
  const runPage: Stage = pageText === "1" ? 1 : pageText === "2" ? 2 : 3;
  const openRun = (id: string) => {
    window.location.hash = RUN_PREFIX + id;
  };
  return (
    <Shell>
      {page === "preview" ? (
        <PageWidth>
          <DesignPreview hash={hash} />
        </PageWidth>
      ) : (
        <RunHistory currentId={runId} onOpen={openRun}>
          {/* A fresh page per run, so opening one from the history shows what a reload of it shows. */}
          <RunPage key={runId ?? "new"} runId={runId} openRun={openRun} page={runPage} />
        </RunHistory>
      )}
    </Shell>
  );
}

function RunPage({
  runId,
  openRun,
  page,
}: {
  runId: string | null;
  openRun: (id: string) => void;
  /** A finished run's page: 1 the competitors, 2 the check, 3 the results (owner, 2026-12-17). */
  page: Stage;
}) {
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const { run, setRun, error: loadError, reconnecting, reload } = useRun(runId);
  const current = run?.id === runId ? run : null;
  const status = current?.status;
  const running = status === "running";
  const finished = status !== undefined && isEnded(status);
  const proposing = status === "proposing";
  const awaiting = status === "awaiting_confirmation";
  const searching = running || finished;
  // founder-view: the run's stage for the step bar. An out-of-scope or stopped run has no stages to show.
  const runStage: Stage | null =
    !current || status === "failed" || current.proposal?.outside_scope
      ? null
      : proposing || awaiting
        ? 1
        : running
          ? 2
          : 3;
  // A finished run has a page per stage; any other run shows its one page.
  const paged = runStage === 3;
  const view: Stage | null = paged ? page : null;
  const goPage = (n: Stage) => {
    if (!runId) return;
    window.location.hash = `${RUN_PREFIX}${runId}/${n}`;
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo?.({ top: 0, behavior: still ? "auto" : "smooth" });
  };
  // When the run moves on while the page is open, go to the top, where the step bar shows the new stage.
  const seenStage = useRef(runStage);
  useEffect(() => {
    if (runStage === null || seenStage.current === null || runStage === seenStage.current) {
      seenStage.current = runStage;
      return;
    }
    seenStage.current = runStage;
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo?.({ top: 0, behavior: still ? "auto" : "smooth" });
  }, [runStage]);
  // The sidebar shows each run's status: tell it at once when this one changes, also when the scope gate ends it.
  const phase = current?.proposal?.outside_scope ? "outside scope" : status;
  useEffect(() => {
    if (phase) window.dispatchEvent(new Event(RUN_STATUS_CHANGED));
  }, [phase]);
  // The stream shows the main agent's steps while it proposes (#32) and ends when the proposal is ready; its
  // steps stay, folded above the proposal, while the founder confirms (a reload then replays them once). A
  // new stream opens for the price search's claims.
  const stage = proposing || awaiting ? "proposal" : searching ? "search" : null;
  const { events, steps, ended } = useRunProgress(stage ? runId : null, stage ?? "");
  // The matrix fills in as claims are labelled, and a found claim's details can be opened: fetch the run
  // again after each found or labelled claim, and when the run ends.
  const changes = events.filter((e) => e.step === "found" || e.step === "labelled").length;
  // A follow-up's model calls count to the run's usage (#43): read the run again after each one.
  const [followUps, setFollowUps] = useState(0);

  // The triggers come from the stream, which needs the run's status first, so they cannot be passed to
  // useRun: read the run again when one changes (not on opening: useRun has just read it).
  const triggers = `${changes}:${ended}:${followUps}`;
  const seen = useRef(triggers);
  useEffect(() => {
    if (seen.current === triggers) return;
    seen.current = triggers;
    reload();
  }, [triggers, reload]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setRun(null);
    try {
      openRun(await startRun(description));
    } catch (err) {
      setError((err as Error).message);
    }
  };

  // A failed confirm, candidate search or answer is shown by the control that failed, not at the page top.
  const confirm = async (competitors: CompetitorChoice[]) => {
    if (!current) return;
    await confirmCompetitors(current.id, competitors);
    setRun({ ...current, status: "running" }); // opens the progress stream of the price search
  };
  const expandSearch = async () => {
    if (!current) throw new Error("The run is not ready for another candidate search.");
    const proposal = await searchMoreCompetitors(current.id);
    setRun({ ...current, proposal });
    return proposal;
  };
  const answer = async (answerText: string, other: boolean) => {
    const question = current?.pending_question;
    if (!current || !question) return;
    await answerQuestion(current.id, question.id, answerText, other);
    setRun({ ...current, pending_question: null });
  };
  // The finished page's "Prices only" / "Prices + all facts"; "See your results" switches it and scrolls.
  const { detail, setDetail, seeEvidence } = useResultDetail();
  const labelledClaims = current?.claims.filter((c) => c.label !== null) ?? [];
  const matrix = current ? (
    <EvidenceSection runId={current.id} claims={running ? labelledClaims : current.claims} />
  ) : null;

  const usage =
    current && hasUsage(current.usage) ? (
      <RunUsage
        usage={current.usage}
        // The same span as the run's live timer and its results banner: from the search's first step (the
        // run's start before any), to the run's end.
        since={searchStartedAt(steps, events) ?? current.started_at}
        until={current.finished_at ?? null}
      />
    ) : null;

  const sections = view === 1 ? CHOICE_SECTIONS : view === 2 ? CHECK_SECTIONS : RESULT_SECTIONS;
  const competitorNames = current?.competitors?.map((c) => c.name) ?? [];
  const searchStart = current ? (searchStartedAt(steps, events) ?? null) : null;
  const took =
    searchStart && current?.finished_at
      ? clock((Date.parse(current.finished_at) - Date.parse(searchStart)) / 1000)
      : null;

  return (
    <SectionNumbers.Provider value={view ? sections : []}>
      <div className="flex flex-1 flex-col gap-8">
        {runStage ? (
          <StageTrack stage={runStage} page={view ?? undefined} onPage={paged ? goPage : undefined} />
        ) : null}
        {/* A finished run's pages are long: a bar of the page's sections stays in view (2026-12-16). */}
        {view ? (
          <SectionBar
            key={view}
            sections={sections}
            jump={view === 3 ? { "evidence-matrix": seeEvidence } : {}}
          />
        ) : null}
        {runId && view !== 2 && view !== 3 ? (
          <div id="what-you-asked" className="grid scroll-mt-36 gap-1">
            <h1 className="flex items-center gap-2.5 text-xl font-semibold tracking-tight text-ink-strong">
              <SectionNumber id="what-you-asked" />
              What You Asked For
            </h1>
            {current ? (
              <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
                {current.product_description}
              </p>
            ) : null}
          </div>
        ) : runId && current ? (
          // On the check and results pages, one line says what the run was for.
          <p className="max-w-[90ch] text-[0.8125rem] text-muted-foreground">
            For: <span className="font-medium text-ink-strong">{current.product_description}</span>
            {` · ${competitorNames.length} competitors · ${current.claims.length} facts checked`}
            {took ? ` in ${took}` : ""}
          </p>
        ) : runId ? null : (
          <StartIntro />
        )}

        {error || loadError ? (
          <p role="alert" className="text-sm text-destructive">
            {error ?? loadError}
          </p>
        ) : null}
        {reconnecting ? (
          <output className="block text-[0.8125rem] text-muted-foreground">
            Reconnecting to the server…
          </output>
        ) : null}
        {proposing && current ? (
          <ProposalSteps steps={steps} startedAt={current.started_at} paused={reconnecting} />
        ) : null}
        {(awaiting || view === 1) && current?.proposal?.proposed_at ? (
          <ProposalSteps
            // A finished run's stream also holds the price search's steps: page 1 shows only the search for
            // competitors, the steps before the proposal was ready.
            steps={
              view === 1
                ? steps.filter(
                    (s) =>
                      !s.competitor && Date.parse(s.at) <= Date.parse(current.proposal?.proposed_at ?? s.at),
                  )
                : steps
            }
            startedAt={current.started_at}
            readyAt={current.proposal.proposed_at}
            competitors={current.proposal.competitors.length}
            outsideScope={current.proposal.outside_scope}
          />
        ) : null}
        {awaiting && current?.proposal ? (
          <CompetitorProposal
            key={current.id}
            proposal={current.proposal}
            onConfirm={confirm}
            onSearchExpand={expandSearch}
          />
        ) : null}
        {view === 1 && current?.proposal ? (
          // The competitors the founder confirmed, read-only: the run has priced these.
          <div id="who-is-closest" className="scroll-mt-36">
            <CompetitorProposal
              key={`${current.id}-confirmed`}
              proposal={current.proposal}
              onConfirm={() => undefined}
              onSearchExpand={() => Promise.reject(new Error("The run is confirmed."))}
              confirmed={current.competitors ?? []}
              confirmedAt={searchStart}
            />
          </div>
        ) : null}
        {status === "failed" && current ? (
          <RunFailed
            reason={current.error ?? null}
            onRetry={async () => openRun(await startRun(current.product_description))}
          />
        ) : null}
        {running && current?.pending_question ? (
          // Above the run stage, so the founder sees that the search waits on them.
          <DirectionQuestion
            key={current.pending_question.id}
            question={current.pending_question}
            onAnswer={answer}
          />
        ) : null}
        {!paged && (running || events.length > 0) ? (
          <RunProgress
            events={events}
            steps={steps}
            claims={current?.claims ?? []}
            competitors={competitorNames}
            done={finished}
            finishedAt={current?.finished_at ?? null}
            paused={reconnecting}
            runId={runId ?? ""}
            onSeeEvidence={finished ? seeEvidence : undefined}
          />
        ) : null}
        {view === 2 && current ? (
          <CheckRecord
            runId={current.id}
            events={events}
            steps={steps}
            claims={current.claims}
            competitors={competitorNames}
            finishedAt={current.finished_at ?? null}
          />
        ) : null}
        {/* Live, the usage sits under what is working; on a finished run it goes to the results' end. */}
        {finished ? null : usage}
        {current && searching && (!running || labelledClaims.length > 0) && !finished ? matrix : null}
        {current && finished && (view === 3 || !paged) ? (
          // At the end the review puts the market range and unit prices above the matrix (decided by the owner).
          <RunReview
            runId={current.id}
            onOpenRun={openRun}
            onFollowUp={() => setFollowUps((n) => n + 1)}
            claims={current.claims}
            competitors={competitorNames}
            evidence={matrix}
            detail={detail}
            onDetail={setDetail}
            onCardAnswered={(card) => {
              const ids = new Set(card.sides.flatMap((s) => s.claim_ids));
              setRun((r) =>
                r
                  ? {
                      ...r,
                      claims: r.claims.map((c) =>
                        ids.has(c.id)
                          ? { ...c, founder_pick: card.answer, founder_dismissed: card.dismissed }
                          : c,
                      ),
                    }
                  : r,
              );
            }}
          />
        ) : null}
        {finished && (view === 3 || !paged) ? usage : null}
        {view ? <PagePager page={view} onPage={goPage} /> : null}

        {runId ? null : (
          <Composer
            description={description}
            onDescription={setDescription}
            onSubmit={submit}
            submitLabel="Find competitors"
          />
        )}
      </div>
    </SectionNumbers.Provider>
  );
}
