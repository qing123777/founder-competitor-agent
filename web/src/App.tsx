import { type FormEvent, useEffect, useState } from "react";
import { getRun, type Run, startRun } from "./api";
import { Directory } from "./Directory";
import { EvidenceMatrix } from "./EvidenceMatrix";
import { isPrototypeHash, PrototypeRoute } from "./prototype/PrototypeRoute";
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
      {isPrototypeHash(hash) ? (
        <PrototypeRoute hash={hash} />
      ) : hash === DIRECTORY ? (
        <Directory />
      ) : (
        <RunPage />
      )}
    </main>
  );
}

function RunPage() {
  const [description, setDescription] = useState("");
  const [url, setUrl] = useState("");
  const [runId, setRunId] = useState<string | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    let stop = false;
    const tick = async () => {
      try {
        const r = await getRun(runId);
        if (stop) return;
        setRun(r);
        if (r.status === "running") setTimeout(tick, POLL_MS);
      } catch (e) {
        if (!stop) setError((e as Error).message);
      }
    };
    tick();
    return () => {
      stop = true;
    };
  }, [runId]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setRun(null);
    try {
      setRunId(await startRun(description, url));
    } catch (err) {
      setError((err as Error).message);
    }
  };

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
        <button type="submit" disabled={run?.status === "running"}>
          Start run
        </button>
      </form>

      {error ? <p role="alert">{error}</p> : null}
      {run?.status === "running" ? <output>Checking the page…</output> : null}
      {run?.status === "failed" ? <p role="alert">The run failed: {run.error}</p> : null}
      {run && run.status !== "running" ? (
        <section aria-label="Evidence matrix">
          <h2>Evidence matrix</h2>
          <EvidenceMatrix runId={run.id} claims={run.claims} />
        </section>
      ) : null}
      {run && run.status !== "running" ? (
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
