import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RunSummary } from "./api";
import { RunHistory, type RunHistoryApi } from "./RunHistory";

const RUNS: RunSummary[] = [
  {
    id: "r2",
    product_description: "Voice agent that answers clinic phone calls after hours",
    status: "running",
    created_at: "2026-12-04T10:41:00Z",
  },
  {
    id: "r1",
    product_description: "AI support agent for SaaS",
    status: "done",
    created_at: "2026-12-01T08:00:00Z",
  },
  {
    id: "r0",
    product_description: "Meeting notes agent",
    status: "failed",
    created_at: "2026-11-30T08:00:00Z",
  },
];

const fakeApi = (runs = RUNS): RunHistoryApi => ({ listRuns: vi.fn(async () => runs) });

afterEach(cleanup);

describe("RunHistory", () => {
  it("lists this browser's runs newest first, with their first words and status, and marks the open one", async () => {
    render(<RunHistory currentId="r1" onOpen={() => {}} api={fakeApi()} />);

    const nav = await screen.findByRole("navigation", { name: "Your runs" });
    const runs = within(nav).getAllByRole("button");
    expect(runs.map((b) => b.textContent)).toEqual([
      expect.stringContaining("Voice agent that answers clinic phone…"),
      expect.stringContaining("AI support agent for SaaS"),
      expect.stringContaining("Meeting notes agent"),
    ]);
    expect(runs[0].textContent).toContain("Searching");
    expect(runs[1].textContent).toContain("Finished");
    expect(runs[2].textContent).toContain("Stopped");
    expect(runs[1].getAttribute("aria-current")).toBe("page");
    expect(
      within(nav)
        .getByRole("link", { name: /New run/ })
        .getAttribute("href"),
    ).toBe("#/");
  });

  it("opens a run when it is clicked", async () => {
    const onOpen = vi.fn();
    render(<RunHistory currentId={null} onOpen={onOpen} api={fakeApi()} />);

    const nav = await screen.findByRole("navigation", { name: "Your runs" });
    fireEvent.click(await within(nav).findByRole("button", { name: /Voice agent/ }));

    expect(onOpen).toHaveBeenCalledWith("r2");
  });

  it("loads the list again when another run opens, so a new run appears", async () => {
    const api = fakeApi();
    const { rerender } = render(<RunHistory currentId={null} onOpen={() => {}} api={api} />);
    await screen.findByRole("navigation", { name: "Your runs" });

    rerender(<RunHistory currentId="r3" onOpen={() => {}} api={api} />);

    await vi.waitFor(() => expect(api.listRuns).toHaveBeenCalledTimes(2));
  });

  it("checks again while a run goes on, so its status does not go stale", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const finished = RUNS.map((r) => ({ ...r, status: "done" as const }));
      const listRuns = vi
        .fn<() => Promise<RunSummary[]>>()
        .mockResolvedValueOnce(RUNS)
        .mockResolvedValue(finished);
      render(<RunHistory currentId={null} onOpen={() => {}} api={{ listRuns }} />);
      const voice = await screen.findByRole("button", { name: /Voice agent/ });
      expect(voice.textContent).toContain("Searching");

      await vi.advanceTimersByTimeAsync(10_000);

      await vi.waitFor(() => expect(voice.textContent).toContain("Finished"));
    } finally {
      vi.useRealTimers();
    }
  });

  it("stops checking once every run has ended", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const api = fakeApi(RUNS.slice(1));
      render(<RunHistory currentId={null} onOpen={() => {}} api={api} />);
      await screen.findByRole("button", { name: /Meeting notes/ });

      await vi.advanceTimersByTimeAsync(30_000);

      expect(api.listRuns).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });

  it("says so when the browser has no runs yet", async () => {
    render(<RunHistory currentId={null} onOpen={() => {}} api={fakeApi([])} />);

    expect(await screen.findByText("No runs yet.")).toBeTruthy();
  });
});
