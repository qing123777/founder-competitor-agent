import { RotateCcw } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";

/** A run that failed: the reason as it came, then a plain next step, trying again with the same
 * description or starting over. */
export function RunFailed({ reason, onRetry }: { reason: string | null; onRetry: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const retry = async () => {
    setBusy(true);
    setError(null);
    try {
      await onRetry();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <section aria-label="Run failed" className="grid max-w-[70ch] justify-items-start gap-3">
      <p role="alert" className="text-sm text-destructive">
        The run failed{reason ? `: ${reason}` : "."}
      </p>
      <p className="text-sm text-muted-foreground">
        Nothing more will happen in this run. Try again with the same description, or start a new run.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" disabled={busy} onClick={retry}>
          <RotateCcw aria-hidden="true" />
          {busy ? "Starting…" : "Try again"}
        </Button>
        <a href="#/" className="text-sm">
          Start a new run
        </a>
      </div>
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </section>
  );
}
