import { type FormEvent, useEffect, useState } from "react";
import { Composer } from "@/components/Composer";
import { Shell } from "@/components/Shell";
import { DesignPreview } from "@/design-preview/DesignPreview";
import { getRun, type Run, startRun } from "./api";
import { Directory } from "./Directory";
import { EvidenceMatrix } from "./EvidenceMatrix";
import { RunReview } from "./RunReview";

const POLL_MS = 1000;

const DIRECTORY = "#/directory";
const PREVIEW = "#/design-preview";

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
  return (
    <Shell
      nav={[
        { href: "#/", label: "New run", current: page !== "directory" },
        { href: DIRECTORY, label: "Company directory", current: page === "directory" },
      ]}
    >
      {page === "directory" ? (
        <Directory />
      ) : page === "preview" ? (
        <DesignPreview hash={hash} />
      ) : (
        <RunPage />
      )}
    </Shell>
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

  const finished = run && run.status !== "running";

  return (
    <div className="flex flex-1 flex-col gap-8">
      {run ? (
        <div className="grid gap-1">
          <h1 className="text-xl font-semibold tracking-tight text-ink-strong">Evidence for your pricing</h1>
          <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">{run.product_description}</p>
        </div>
      ) : (
        <div className="mx-auto grid w-full max-w-3xl flex-1 content-center gap-2 py-10 text-center">
          <h1 className="text-2xl font-semibold tracking-tight text-ink-strong">What are you pricing?</h1>
          <p className="mx-auto max-w-[52ch] text-muted-foreground">
            Describe your product. The agent finds the competitors closest to it, reads their pricing pages
            and labels every claim with its source. It never suggests a price.
          </p>
        </div>
      )}

      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
      {run?.status === "running" ? (
        <output className="flex items-center gap-2 text-[0.8125rem] text-muted-foreground">
          <span aria-hidden="true" className="size-2 animate-pulse rounded-full bg-ink-strong" />
          Checking the page…
        </output>
      ) : null}
      {run?.status === "failed" ? (
        <p role="alert" className="text-sm text-destructive">
          The run failed: {run.error}
        </p>
      ) : null}
      {finished ? (
        <section aria-label="Evidence matrix" className="grid gap-3">
          <h2 className="text-base font-semibold text-ink-strong">Evidence matrix</h2>
          <EvidenceMatrix runId={run.id} claims={run.claims} />
        </section>
      ) : null}
      {finished ? (
        <RunReview
          runId={run.id}
          onOpenRun={(id) => {
            setRun(null);
            setRunId(id);
          }}
        />
      ) : null}

      {run ? null : (
        <Composer
          description={description}
          onDescription={setDescription}
          onSubmit={submit}
          submitLabel="Start run"
        >
          <div className="grid gap-1 border-t border-border px-1 pt-2">
            <label htmlFor="competitor-url" className="text-xs font-medium text-muted-foreground">
              Competitor pricing page
            </label>
            <input
              id="competitor-url"
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://example.com/pricing"
              className="w-full bg-transparent text-[0.8125rem] outline-none placeholder:text-muted-foreground"
            />
          </div>
        </Composer>
      )}
    </div>
  );
}
