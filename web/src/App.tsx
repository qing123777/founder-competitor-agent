import { type FormEvent, useEffect, useState } from "react";
import { Composer } from "@/components/Composer";
import { PageWidth, Shell } from "@/components/Shell";
import { DesignPreview } from "@/design-preview/DesignPreview";
import {
  answerQuestion,
  type CompetitorChoice,
  confirmCompetitors,
  getRun,
  isEnded,
  isLive,
  type Run,
  startRun,
} from "./api";
import { CompetitorProposal } from "./CompetitorProposal";
import { DirectionQuestion } from "./DirectionQuestion";
import { Directory } from "./Directory";
import { EvidenceSection } from "./EvidenceMatrix";
import { ProposalSteps } from "./ProposalSteps";
import { searchStartedAt } from "./pipeline";
import { RunFailed } from "./RunFailed";
import { RunHistory } from "./RunHistory";
import { RunProgress } from "./RunProgress";
import { RunReview } from "./RunReview";
import { hasUsage, RunUsage } from "./RunUsage";
import { useRunProgress } from "./useRunProgress";

// While the run goes on, the page polls it for a question from an agent and for the end of the proposal.
const POLL_MS = 1000;

const DIRECTORY = "#/directory";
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
  const page = hash === DIRECTORY ? "directory" : hash.startsWith(PREVIEW) ? "preview" : "run";
  // The run is in the address, so a reload during a run shows it again.
  const runId = hash.startsWith(RUN_PREFIX) ? hash.slice(RUN_PREFIX.length) : null;
  const openRun = (id: string) => {
    window.location.hash = RUN_PREFIX + id;
  };
  return (
    <Shell
      nav={[
        // "New run" is the current page only on the start page, not while a past run is open.
        { href: "#/", label: "New run", current: page === "run" && runId === null },
        { href: DIRECTORY, label: "Company directory", current: page === "directory" },
      ]}
    >
      {page === "directory" ? (
        <PageWidth>
          <Directory />
        </PageWidth>
      ) : page === "preview" ? (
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
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const current = run?.id === runId ? run : null;
  const status = current?.status;
  const running = status === "running";
  const finished = status !== undefined && isEnded(status);
  const proposing = status === "proposing";
  const awaiting = status === "awaiting_confirmation";
  const searching = running || finished;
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

  // biome-ignore lint/correctness/useExhaustiveDependencies: `changes`, `ended` and `followUps` are refetch triggers.
  useEffect(() => {
    if (!runId) {
      setRun(null);
      return;
    }
    let stop = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      try {
        const r = await getRun(runId);
        if (stop) return;
        setRun(r);
        // While the run goes on, an agent may ask a question: look for it every second.
        if (isLive(r.status)) timer = setTimeout(load, POLL_MS);
      } catch (e) {
        if (!stop) setError((e as Error).message);
      }
    };
    load();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [runId, changes, ended, followUps]);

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

  const confirm = async (competitors: CompetitorChoice[]) => {
    if (!current) return;
    setError(null);
    try {
      await confirmCompetitors(current.id, competitors);
      setRun({ ...current, status: "running" }); // opens the progress stream of the price search
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const answer = async (answerText: string, other: boolean) => {
    const question = current?.pending_question;
    if (!current || !question) return;
    setError(null);
    try {
      await answerQuestion(current.id, question.id, answerText, other);
      setRun({ ...current, pending_question: null });
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const labelledClaims = current?.claims.filter((c) => c.label !== null) ?? [];
  const matrix = current ? (
    <EvidenceSection runId={current.id} claims={running ? labelledClaims : current.claims} />
  ) : null;

  return (
    <div className="flex flex-1 flex-col gap-8">
      {runId ? (
        <div className="grid gap-1">
          <h1 className="text-xl font-semibold tracking-tight text-ink-strong">Evidence for your pricing</h1>
          {current ? (
            <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
              {current.product_description}
            </p>
          ) : null}
        </div>
      ) : (
        <div className="mx-auto grid w-full max-w-3xl flex-1 content-center gap-2 py-10 text-center">
          <h1 className="text-2xl font-semibold tracking-tight text-ink-strong">What are you pricing?</h1>
          <p className="mx-auto max-w-[68ch] text-muted-foreground">
            Your closest competitors' prices,{" "}
            <strong className="font-semibold text-ink-strong">every claim linked to its source</strong>.{" "}
            <strong className="font-semibold text-ink-strong">No suggested price.</strong>
          </p>
        </div>
      )}

      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
      {proposing && current ? <ProposalSteps steps={steps} startedAt={current.started_at} /> : null}
      {awaiting && current?.proposal?.proposed_at ? (
        <ProposalSteps
          steps={steps}
          startedAt={current.started_at}
          readyAt={current.proposal.proposed_at}
          competitors={current.proposal.competitors.length}
        />
      ) : null}
      {awaiting && current?.proposal ? (
        <CompetitorProposal key={current.id} proposal={current.proposal} onConfirm={confirm} />
      ) : null}
      {status === "failed" && current ? (
        <RunFailed
          reason={current.error ?? null}
          onRetry={async () => openRun(await startRun(current.product_description))}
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
          runId={runId ?? ""}
        />
      ) : null}
      {current && hasUsage(current.usage) ? (
        <RunUsage
          usage={current.usage}
          // The same span as the run's live timer and its "Finished in": from the search's first step (the
          // run's start before any), to the run's end.
          since={searchStartedAt(steps, events) ?? current.started_at}
          until={current.finished_at ?? null}
        />
      ) : null}
      {running && current?.pending_question ? (
        <DirectionQuestion
          key={current.pending_question.id}
          question={current.pending_question}
          onAnswer={answer}
        />
      ) : null}
      {current && searching && (!running || labelledClaims.length > 0) && !finished ? matrix : null}
      {current && finished ? (
        // At the end the review puts the market range and unit prices above the matrix (decided by the owner).
        <RunReview
          runId={current.id}
          onOpenRun={openRun}
          onFollowUp={() => setFollowUps((n) => n + 1)}
          claims={current.claims}
          evidence={matrix}
          onCardAnswered={(card) => {
            const ids = new Set(card.sides.flatMap((s) => s.claim_ids));
            setRun((r) =>
              r
                ? {
                    ...r,
                    claims: r.claims.map((c) => (ids.has(c.id) ? { ...c, founder_pick: card.answer } : c)),
                  }
                : r,
            );
          }}
        />
      ) : null}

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
