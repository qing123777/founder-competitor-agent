import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { useEffect, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RunSummary } from "./api";
import { RUN_STATUS_CHANGED, RunHistory, type RunHistoryApi } from "./RunHistory";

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

  it("loads the list again at once when the open run's page says its status changed", async () => {
    const api = fakeApi();
    render(<RunHistory currentId="r3" onOpen={() => {}} api={api} />);
    await screen.findByRole("navigation", { name: "Your runs" });

    window.dispatchEvent(new Event(RUN_STATUS_CHANGED));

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

  it("keeps checking while the open run waits for the founder, so confirming it shows Searching (#45)", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const waiting: RunSummary = { ...RUNS[0], id: "r3", status: "awaiting_confirmation" };
      const confirmed: RunSummary = { ...waiting, status: "running" };
      const listRuns = vi
        .fn<() => Promise<RunSummary[]>>()
        .mockResolvedValueOnce([waiting, ...RUNS.slice(1)])
        .mockResolvedValue([confirmed, ...RUNS.slice(1)]);
      render(<RunHistory currentId="r3" onOpen={() => {}} api={{ listRuns }} />);
      const row = await screen.findByRole("button", { name: /Voice agent/ });
      expect(row.textContent).toContain("Waiting for you");

      await vi.advanceTimersByTimeAsync(10_000);

      await vi.waitFor(() => expect(row.textContent).toContain("Searching"));
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows an out-of-scope proposal as ended, with no action waiting (#49)", async () => {
    const outside: RunSummary = {
      ...RUNS[0],
      id: "r3",
      status: "awaiting_confirmation",
      outside_scope: true,
    };
    render(<RunHistory currentId="r3" onOpen={() => {}} api={fakeApi([outside])} />);

    const row = await screen.findByRole("button", { name: /Voice agent/ });
    expect(row.textContent).toContain("Outside scope");
    expect(row.textContent).not.toContain("Waiting for you");
  });

  it("stops checking once no run goes on by itself", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      // A run waiting for the founder does not go on by itself either, as on the run page.
      const waiting: RunSummary = { ...RUNS[0], id: "r3", status: "awaiting_confirmation" };
      const api = fakeApi([waiting, ...RUNS.slice(1)]);
      render(<RunHistory currentId={null} onOpen={() => {}} api={api} />);
      await screen.findByRole("button", { name: /Meeting notes/ });

      await vi.advanceTimersByTimeAsync(30_000);

      expect(api.listRuns).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });

  it("says so when the list cannot load, and tries again on request", async () => {
    const listRuns = vi
      .fn<() => Promise<RunSummary[]>>()
      .mockRejectedValueOnce(new Error("down"))
      .mockResolvedValue(RUNS);
    render(<RunHistory currentId={null} onOpen={() => {}} api={{ listRuns }} />);

    const nav = await screen.findByRole("navigation", { name: "Your runs" });
    expect(await within(nav).findByText("Could not load your runs.")).toBeTruthy();
    expect(within(nav).queryByText("No runs yet.")).toBeNull();
    fireEvent.click(within(nav).getByRole("button", { name: "Try again" }));

    expect(await within(nav).findByRole("button", { name: /Voice agent/ })).toBeTruthy();
  });

  describe("on a phone, the drawer", () => {
    let api = fakeApi();
    // Back to no hash, without a hashchange event that would reach the next test.
    afterEach(() => {
      window.history.replaceState(null, "", window.location.pathname);
    });
    // Like App, it draws the page again when the address changes.
    function LikeTheApp() {
      const [hash, setHash] = useState(window.location.hash);
      useEffect(() => {
        const onChange = () => setHash(window.location.hash);
        window.addEventListener("hashchange", onChange);
        return () => window.removeEventListener("hashchange", onChange);
      }, []);
      return <RunHistory currentId={hash} onOpen={() => {}} api={api} />;
    }

    const openDrawer = async () => {
      api = fakeApi();
      render(<LikeTheApp />);
      const trigger = screen.getByRole("button", { name: "Your runs" });
      expect(trigger.getAttribute("aria-expanded")).toBe("false");
      fireEvent.click(trigger);
      const drawer = await screen.findByRole("dialog", { name: "Your runs" });
      expect(drawer.getAttribute("aria-modal")).toBe("true");
      expect(trigger.getAttribute("aria-expanded")).toBe("true");
      return { trigger, drawer };
    };

    it("takes the focus, closes on Escape and gives the focus back", async () => {
      const { trigger, drawer } = await openDrawer();
      await vi.waitFor(() => expect(drawer.contains(document.activeElement)).toBe(true));

      fireEvent.keyDown(document, { key: "Escape" });

      expect(screen.queryByRole("dialog")).toBeNull();
      expect(document.activeElement).toBe(trigger);
    });

    it("closes when New run is picked", async () => {
      const { drawer } = await openDrawer();

      expect(
        within(drawer)
          .getByRole("link", { name: /New run/ })
          .getAttribute("href"),
      ).toBe("#/");
      // jsdom does not follow the link; the browser changes the address, then fires hashchange.
      window.location.hash = "#/";

      await vi.waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    });
  });

  it("says so when the browser has no runs yet", async () => {
    render(<RunHistory currentId={null} onOpen={() => {}} api={fakeApi([])} />);

    expect(await screen.findByText("No runs yet.")).toBeTruthy();
  });
});

describe("collapsing the sidebar", () => {
  afterEach(() => {
    try {
      localStorage.clear();
    } catch {
      // nothing stored
    }
  });

  it("folds to a narrow rail, opens again, and remembers the choice", async () => {
    const { unmount } = render(<RunHistory currentId={null} onOpen={() => {}} api={fakeApi()} />);
    const sidebar = screen.getByRole("complementary", { name: "Run history" });
    await within(sidebar).findByRole("navigation", { name: "Your runs" });

    fireEvent.click(within(sidebar).getByRole("button", { name: "Hide your runs" }));
    expect(within(sidebar).queryByRole("navigation", { name: "Your runs" })).toBeNull();
    // The rail still starts a new run.
    expect(within(sidebar).getByRole("link", { name: "New run" }).getAttribute("href")).toBe("#/");

    unmount();
    render(<RunHistory currentId={null} onOpen={() => {}} api={fakeApi()} />);
    const again = screen.getByRole("complementary", { name: "Run history" });
    expect(within(again).queryByRole("navigation", { name: "Your runs" })).toBeNull();
    fireEvent.click(within(again).getByRole("button", { name: "Show your runs" }));
    expect(await within(again).findByRole("navigation", { name: "Your runs" })).toBeTruthy();
  });
});
