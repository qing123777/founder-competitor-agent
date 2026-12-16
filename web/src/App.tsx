import { type FormEvent, useEffect, useRef, useState } from "react";
import { Composer } from "@/components/Composer";
import { SectionBar } from "@/components/SectionBar";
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
import { CompetitorProposal } from "./CompetitorProposal";
import { DirectionQuestion } from "./DirectionQuestion";
import { EvidenceSection } from "./EvidenceMatrix";
import { ProposalSteps } from "./ProposalSteps";
import { searchStartedAt } from "./pipeline";
import { RunFailed } from "./RunFailed";
import { RUN_STATUS_CHANGED, RunHistory } from "./RunHistory";
import { RunProgress } from "./RunProgress";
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
  // The run is in the address, so a reload during a run shows it again.
  const runId = hash.startsWith(RUN_PREFIX) ? hash.slice(RUN_PREFIX.length) : null;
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
          <RunPage key={runId ?? "new"} runId={runId} openRun={openRun} />
        </RunHistory>
      )}
    </Shell>
  );
}

function RunPage({ runId, openRun }: { runId: string | null; openRun: (id: string) => void }) {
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

  return (
    <div className="flex flex-1 flex-col gap-8">
      {runStage ? <StageTrack stage={runStage} /> : null}
      {/* The finished page is long: a bar of its four sections stays in view (2026-12-16). */}
      {finished ? <SectionBar jump={{ "evidence-matrix": seeEvidence }} /> : null}
      {runId ? (
        <div id="what-you-asked" className="grid scroll-mt-36 gap-1">
          <h1 className="text-xl font-semibold tracking-tight text-ink-strong">What You Asked For</h1>
          {current ? (
            <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
              {current.product_description}
            </p>
          ) : null}
        </div>
      ) : (
        <StartIntro />
      )}

      {error || loadError ? (
        <p role="alert" className="text-sm text-destructive">
          {error ?? loadError}
        </p>
      ) : null}
      {reconnecting ? (
        <output className="block text-[0.8125rem] text-muted-foreground">Reconnecting to the server…</output>
      ) : null}
      {proposing && current ? (
        <ProposalSteps steps={steps} startedAt={current.started_at} paused={reconnecting} />
      ) : null}
      {awaiting && current?.proposal?.proposed_at ? (
        <ProposalSteps
          steps={steps}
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
      {running || events.length > 0 ? (
        <RunProgress
          events={events}
          steps={steps}
          claims={current?.claims ?? []}
          competitors={current?.competitors?.map((c) => c.name) ?? []}
          done={finished}
          finishedAt={current?.finished_at ?? null}
          paused={reconnecting}
          runId={runId ?? ""}
          onSeeEvidence={finished ? seeEvidence : undefined}
        />
      ) : null}
      {/* Live, the usage sits under what is working; on a finished run it goes to the page's end. */}
      {finished ? null : usage}
      {current && searching && (!running || labelledClaims.length > 0) && !finished ? matrix : null}
      {current && finished ? (
        // At the end the review puts the market range and unit prices above the matrix (decided by the owner).
        <RunReview
          runId={current.id}
          onOpenRun={openRun}
          onFollowUp={() => setFollowUps((n) => n + 1)}
          claims={current.claims}
          competitors={current.competitors?.map((c) => c.name) ?? []}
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
      {finished ? usage : null}

      {runId ? null : (
        <Composer
          description={description}
          onDescription={setDescription}
          onSubmit={submit}
          submitLabel="Find competitors"
        />
      )}
    </div>
  );
}
