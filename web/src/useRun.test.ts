import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, type Run } from "./api";
import { useRun } from "./useRun";

const run = (status: Run["status"]) => ({ id: "r1", status }) as Run;

async function flush() {
  await act(async () => {});
}

describe("useRun", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("polls a live run every second and stops once it has ended", async () => {
    const fetchRun = vi.fn().mockResolvedValueOnce(run("proposing")).mockResolvedValueOnce(run("failed"));
    const { result } = renderHook(() => useRun("r1", "", fetchRun));
    await flush();
    expect(result.current.run?.status).toBe("proposing");
    await act(async () => vi.advanceTimersByTime(1000));
    expect(result.current.run?.status).toBe("failed");
    await act(async () => vi.advanceTimersByTime(10_000));
    expect(fetchRun).toHaveBeenCalledTimes(2);
  });

  it("after a server error or a lost connection, says it is reconnecting and keeps trying (#48)", async () => {
    const fetchRun = vi
      .fn()
      .mockResolvedValueOnce(run("proposing"))
      .mockRejectedValueOnce(new ApiError("Could not load the run (502).", 502))
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(run("failed"));
    const { result } = renderHook(() => useRun("r1", "", fetchRun));
    await flush();
    await act(async () => vi.advanceTimersByTime(1000));
    expect(result.current.reconnecting).toBe(true);
    expect(result.current.error).toBeNull();

    await act(async () => vi.advanceTimersByTime(1000)); // first retry: still down
    expect(result.current.reconnecting).toBe(true);
    await act(async () => vi.advanceTimersByTime(2000)); // waits longer each time
    expect(result.current.run?.status).toBe("failed");
    expect(result.current.reconnecting).toBe(false);
  });

  it("shows a request the server refuses (a 4xx) as an error, without retrying", async () => {
    const fetchRun = vi.fn().mockRejectedValue(new ApiError("Could not load the run (404).", 404));
    const { result } = renderHook(() => useRun("r1", "", fetchRun));
    await flush();
    expect(result.current.error).toBe("Could not load the run (404).");
    expect(result.current.reconnecting).toBe(false);
    await act(async () => vi.advanceTimersByTime(30_000));
    expect(fetchRun).toHaveBeenCalledTimes(1);
  });
});
