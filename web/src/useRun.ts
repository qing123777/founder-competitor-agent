import { type Dispatch, type SetStateAction, useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getRun, isLive, type Run } from "./api";

// While the run goes on, the page polls it for a question from an agent and for the end of the proposal.
const POLL_MS = 1000;
// After a server error or a lost connection (a redeploy restarts the server), wait longer each try (#48).
const RETRY_MS = [1000, 2000, 4000, 8000, 15000];

/** Worth trying again: the server failed (5xx), could not be reached, or a proxy answered with its own
 * error page instead of JSON; a 4xx would fail the same way again. */
const retryable = (e: unknown) =>
  e instanceof TypeError || e instanceof SyntaxError || (e instanceof ApiError && e.status >= 500);

export interface RunState {
  run: Run | null;
  setRun: Dispatch<SetStateAction<Run | null>>;
  /** Why the run could not be loaded, when trying again would not help. */
  error: string | null;
  /** The server is out of reach for now; the page keeps trying. */
  reconnecting: boolean;
  /** Read the run again now (after a new fact, the stream's end, a follow-up). */
  reload: () => void;
}

/** The run, read again every second while it is live, and on `reload`. */
export function useRun(runId: string | null, fetchRun = getRun): RunState {
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reconnecting, setReconnecting] = useState(false);
  const loader = useRef<() => void>(() => {});

  useEffect(() => {
    // A new run (or none) starts clean: no error or reconnecting left over from the last one.
    setError(null);
    setReconnecting(false);
    if (!runId) {
      setRun(null);
      return;
    }
    let stop = false;
    let failures = 0;
    let latest = 0; // only the latest read schedules the next, so a reload never doubles the polling
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      const mine = ++latest;
      clearTimeout(timer);
      try {
        const r = await fetchRun(runId);
        if (stop || mine !== latest) return;
        failures = 0;
        setReconnecting(false);
        setError(null);
        setRun(r);
        if (isLive(r.status)) timer = setTimeout(load, POLL_MS);
      } catch (e) {
        if (stop || mine !== latest) return;
        if (retryable(e)) {
          setReconnecting(true);
          timer = setTimeout(load, RETRY_MS[Math.min(failures++, RETRY_MS.length - 1)]);
        } else {
          setError((e as Error).message);
        }
      }
    };
    loader.current = load;
    load();
    return () => {
      stop = true;
      clearTimeout(timer);
      loader.current = () => {};
    };
  }, [runId, fetchRun]);

  const reload = useCallback(() => loader.current(), []);
  return { run, setRun, error, reconnecting, reload };
}
