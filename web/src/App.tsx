import { type FormEvent, useEffect, useState } from "react";
import { type CompetitorChoice, confirmCompetitors, getRun, type Run, startRun } from "./api";
import { CompetitorProposal } from "./CompetitorProposal";
import { Directory } from "./Directory";
import { EvidenceMatrix } from "./EvidenceMatrix";
import { RunReview } from "./RunReview";

const POLL_MS = 1000;

const DIRECTORY = "#/directory";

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
      {hash === DIRECTORY ? <Directory /> : <RunPage />}
    </main>
  );
}

function RunPage() {
  const [description, setDescription] = useState("");
  // The run being followed; a new object starts polling again (after the founder confirms competitors).
  const [watch, setWatch] = useState<{ id: string } | null>(null);
  const setRunId = (id: string) => setWatch({ id });
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!watch) return;
    let stop = false;
    const tick = async () => {
      try {
        const r = await getRun(watch.id);
        if (stop) return;
        setRun(r);
        if (r.status === "running" || r.status === "proposing") setTimeout(tick, POLL_MS);
      } catch (e) {
        if (!stop) setError((e as Error).message);
      }
    };
    tick();
    return () => {
      stop = true;
    };
  }, [watch]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setRun(null);
    try {
      setRunId(await startRun(description));
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const confirm = async (competitors: CompetitorChoice[]) => {
    if (!run) return;
    setError(null);
    try {
      await confirmCompetitors(run.id, competitors);
      setRun({ ...run, status: "running" });
      setRunId(run.id); // follow the price search
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const busy = run?.status === "running" || run?.status === "proposing";
  const finished = run?.status === "done" || run?.status === "failed";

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
      {run?.status === "proposing" ? <output>Finding competitors…</output> : null}
      {run?.status === "awaiting_confirmation" && run.proposal ? (
        <CompetitorProposal key={run.id} proposal={run.proposal} onConfirm={confirm} />
      ) : null}
      {run?.status === "running" ? <output>Checking the pages…</output> : null}
      {run?.status === "failed" ? <p role="alert">The run failed: {run.error}</p> : null}
      {run && finished ? (
        <section aria-label="Evidence matrix">
          <h2>Evidence matrix</h2>
          <EvidenceMatrix runId={run.id} claims={run.claims} />
        </section>
      ) : null}
      {run && finished ? (
        <RunReview
          runId={run.id}
          onOpenRun={(id) => {
            setRun(null);
            setRunId(id);
          }}
        />
      ) : null}
    </>
  );
}
