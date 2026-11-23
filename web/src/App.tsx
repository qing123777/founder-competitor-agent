import { type FormEvent, useEffect, useState } from "react";
import { getRun, type Run, startRun } from "./api";
import { Directory } from "./Directory";
import { EvidenceMatrix } from "./EvidenceMatrix";
import { RunProgress } from "./RunProgress";
import { RunReview } from "./RunReview";
import { useRunProgress } from "./useRunProgress";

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
  const [url, setUrl] = useState("");
  // The run is in the address, so a reload during a run shows it again.
  const runId = hash.startsWith(RUN_PREFIX) ? hash.slice(RUN_PREFIX.length) : null;
  const openRun = (id: string) => {
    window.location.hash = RUN_PREFIX + id;
  };
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { events, ended } = useRunProgress(runId);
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
    getRun(runId)
      .then((r) => {
        if (!stop) setRun(r);
      })
      .catch((e) => {
        if (!stop) setError((e as Error).message);
      });
    return () => {
      stop = true;
    };
  }, [runId, changes, ended]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setRun(null);
    try {
      openRun(await startRun(description, url));
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const current = run?.id === runId ? run : null;
  const running = current?.status === "running";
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
        <label htmlFor="competitor-url">Competitor pricing page</label>
        <input
          id="competitor-url"
          type="url"
          required
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://example.com/pricing"
        />
        <button type="submit" disabled={running}>
          Start run
        </button>
      </form>

      {error ? <p role="alert">{error}</p> : null}
      {running ? <output>Checking the page…</output> : null}
      {current?.status === "failed" ? <p role="alert">The run failed: {current.error}</p> : null}
      {runId ? <RunProgress events={events} claims={current?.claims ?? []} /> : null}
      {current && (!running || labelledClaims.length > 0) ? (
        <section aria-label="Evidence matrix">
          <h2>Evidence matrix</h2>
          <EvidenceMatrix runId={current.id} claims={running ? labelledClaims : current.claims} />
        </section>
      ) : null}
      {current && !running ? <RunReview runId={current.id} onOpenRun={openRun} /> : null}
    </>
  );
}
