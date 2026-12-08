import { type Dispatch, type SetStateAction, useEffect, useState } from "react";
import { ApiError, getRun, isLive, type Run } from "./api";

// While the run goes on, the page polls it for a question from an agent and for the end of the proposal.
const POLL_MS = 1000;
// After a server error or a lost connection (a redeploy restarts the server), wait longer each try (#48).
const RETRY_MS = [1000, 2000, 4000, 8000, 15000];

/** Worth trying again: the server failed (5xx) or could not be reached; a 4xx would fail the same way. */
const passing = (e: unknown) => e instanceof TypeError || (e instanceof ApiError && e.status >= 500);

export interface RunState {
  run: Run | null;
  setRun: Dispatch<SetStateAction<Run | null>>;
  /** Why the run could not be loaded, when trying again would not help. */
  error: string | null;
  /** The server is out of reach for now; the page keeps trying. */
  reconnecting: boolean;
}

/** The run, read again every second while it is live, and whenever `refetch` changes. */
export function useRun(runId: string | null, refetch: string, fetchRun = getRun): RunState {
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reconnecting, setReconnecting] = useState(false);

  // biome-ignore lint/correctness/useExhaustiveDependencies: `refetch` is a refetch trigger.
  useEffect(() => {
    if (!runId) {
      setRun(null);
      return;
    }
    let stop = false;
    let failures = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      try {
        const r = await fetchRun(runId);
        if (stop) return;
        failures = 0;
        setReconnecting(false);
        setError(null);
        setRun(r);
        if (isLive(r.status)) timer = setTimeout(load, POLL_MS);
      } catch (e) {
        if (stop) return;
        if (passing(e)) {
          setReconnecting(true);
          timer = setTimeout(load, RETRY_MS[Math.min(failures++, RETRY_MS.length - 1)]);
        } else {
          setError((e as Error).message);
        }
      }
    };
    load();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [runId, refetch, fetchRun]);

  return { run, setRun, error, reconnecting };
}
