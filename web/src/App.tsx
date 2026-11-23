import { type FormEvent, useEffect, useState } from "react";
import { type CompetitorChoice, confirmCompetitors, getRun, type Run, startRun } from "./api";
import { CompetitorProposal } from "./CompetitorProposal";
import { Directory } from "./Directory";
import { EvidenceMatrix } from "./EvidenceMatrix";
import { RunProgress } from "./RunProgress";
import { RunReview } from "./RunReview";
import { useRunProgress } from "./useRunProgress";

// While the main agent proposes competitors there are no progress events yet, so the page polls the run.
const POLL_MS = 1000;

const DIRECTORY = "#/directory";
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
  return (
    <main className="page">
      <h1>Pricing Evidence</h1>
      <nav aria-label="Pages" className="nav">
        <a href="#/" aria-current={hash === DIRECTORY ? undefined : "page"}>
          New run
        </a>
        <a href={DIRECTORY} aria-current={hash === DIRECTORY ? "page" : undefined}>
          Company directory
        </a>
      </nav>
      {hash === DIRECTORY ? <Directory /> : <RunPage hash={hash} />}
    </main>
  );
}

function RunPage({ hash }: { hash: string }) {
  const [description, setDescription] = useState("");
  // The run is in the address, so a reload during a run shows it again.
  const runId = hash.startsWith(RUN_PREFIX) ? hash.slice(RUN_PREFIX.length) : null;
  const openRun = (id: string) => {
    window.location.hash = RUN_PREFIX + id;
  };
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const current = run?.id === runId ? run : null;
  const status = current?.status;
  const running = status === "running";
  const finished = status === "done" || status === "failed";
  // Claims exist only once the founder has confirmed the competitors, so the progress stream opens then.
  const searching = running || finished;
  const { events, ended } = useRunProgress(searching ? runId : null);
  // The matrix fills in as claims are labelled, and a found claim's details can be opened: fetch the run
  // again after each found or labelled claim, and when the run ends.
  const changes = events.filter((e) => e.step === "found" || e.step === "labelled").length;

  // biome-ignore lint/correctness/useExhaustiveDependencies: `changes` and `ended` are refetch triggers.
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
        if (r.status === "proposing") timer = setTimeout(load, POLL_MS);
      } catch (e) {
        if (!stop) setError((e as Error).message);
      }
    };
    load();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [runId, changes, ended]);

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
  const busy = running || status === "proposing";
  const labelledClaims = current?.claims.filter((c) => c.label !== null) ?? [];

  return (
    <>
      <form className="start" onSubmit={submit}>
        <label htmlFor="description">Your product and customers</label>
        <textarea
          id="description"
          required
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="An AI support agent for SaaS companies with 20-200 staff"
        />
        <button type="submit" disabled={busy}>
          Start run
        </button>
      </form>

      {error ? <p role="alert">{error}</p> : null}
      {status === "proposing" ? <output>Finding competitors…</output> : null}
      {status === "awaiting_confirmation" && current?.proposal ? (
        <CompetitorProposal key={current.id} proposal={current.proposal} onConfirm={confirm} />
      ) : null}
      {running ? <output>Checking the pages…</output> : null}
      {status === "failed" ? <p role="alert">The run failed: {current?.error}</p> : null}
      {running || events.length > 0 ? <RunProgress events={events} claims={current?.claims ?? []} /> : null}
      {current && searching && (!running || labelledClaims.length > 0) ? (
        <section aria-label="Evidence matrix">
          <h2>Evidence matrix</h2>
          <EvidenceMatrix runId={current.id} claims={running ? labelledClaims : current.claims} />
        </section>
      ) : null}
      {current && finished ? <RunReview runId={current.id} onOpenRun={openRun} /> : null}
    </>
  );
}
