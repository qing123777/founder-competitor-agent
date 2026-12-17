import { act, cleanup, render, renderHook, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentStepEvent } from "./api";
import { ProposalSteps } from "./ProposalSteps";
import { useRunProgress } from "./useRunProgress";

const STARTED = "2026-12-04T10:00:00Z";
let nextId = 1;
const step = (call: number, kind: AgentStepEvent["step"], caption: string, at: string): AgentStepEvent => ({
  id: nextId++,
  claim_id: null,
  tool_call: call,
  step: kind,
  agent: "main",
  caption,
  label: null,
  at,
});

const KB = "Searching the web: AI support agents";
const WEB = "Searching the web: AI support agent pricing";
const steps = (): AgentStepEvent[] => [
  step(1, "tool_start", KB, "2026-12-04T10:00:03Z"),
  step(1, "tool_done", KB, "2026-12-04T10:00:04Z"),
  step(2, "tool_start", WEB, "2026-12-04T10:01:11Z"),
];

const rows = () =>
  within(screen.getByRole("list", { name: "Steps" }))
    .getAllByRole("listitem")
    .map((li) => li.textContent);

const THINK = "Deciding what to do next";

describe("ProposalSteps", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-04T10:01:15Z"));
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("lists each step in order with how long it took; the current one counts up", () => {
    render(<ProposalSteps steps={steps()} startedAt={STARTED} />);
    expect(screen.getByRole("region", { name: "Finding competitors" })).toBeTruthy();
    expect(rows()).toEqual([
      "Done: Reading your product description0:03",
      `Done: ${KB}0:01`,
      `Done: ${THINK}1:07`,
      `In progress: ${WEB}0:04`,
    ]);
    act(() => vi.advanceTimersByTime(2000));
    expect(rows().at(-1)).toBe(`In progress: ${WEB}0:06`);
  });

  it("shows the time since the run started, ticking every second", () => {
    render(<ProposalSteps steps={steps()} startedAt={STARTED} />);
    expect(screen.getByLabelText("Elapsed time").textContent).toBe("1:15");
    act(() => vi.advanceTimersByTime(2000));
    expect(screen.getByLabelText("Elapsed time").textContent).toBe("1:17");
  });

  it("stops its timers while the server is out of reach (#48)", () => {
    render(<ProposalSteps steps={steps()} startedAt={STARTED} paused />);
    act(() => vi.advanceTimersByTime(5000));
    expect(screen.getByLabelText("Elapsed time").textContent).toBe("1:15");
    expect(rows().at(-1)).toBe(`In progress: ${WEB}0:04`);
  });

  it("while no tool call runs, the agent is thinking: a row of its own, counting up", () => {
    const { rerender } = render(<ProposalSteps steps={[]} startedAt={STARTED} />);
    expect(rows()).toEqual(["In progress: Reading your product description1:15"]);

    rerender(<ProposalSteps steps={steps().slice(0, 2)} startedAt={STARTED} />);
    expect(rows()).toEqual([
      "Done: Reading your product description0:03",
      `Done: ${KB}0:01`,
      `In progress: ${THINK}1:11`,
    ]);
  });

  it("starts thinking only once every call running at the same time has ended", () => {
    const parallel: AgentStepEvent[] = [
      step(1, "tool_start", KB, "2026-12-04T10:00:03Z"),
      step(2, "tool_start", WEB, "2026-12-04T10:00:03Z"),
      step(1, "tool_done", KB, "2026-12-04T10:00:05Z"),
    ];
    const { rerender } = render(<ProposalSteps steps={parallel} startedAt={STARTED} />);
    expect(rows()).toEqual([
      "Done: Reading your product description0:03",
      `Done: ${KB}0:02`,
      `In progress: ${WEB}1:12`,
    ]);
    rerender(
      <ProposalSteps
        steps={[...parallel, step(2, "tool_done", WEB, "2026-12-04T10:00:09Z")]}
        startedAt={STARTED}
      />,
    );
    expect(rows().slice(2)).toEqual([`Done: ${WEB}0:06`, `In progress: ${THINK}1:06`]);
  });

  it("marks a call that failed as failed, with no check", () => {
    const failed: AgentStepEvent[] = [
      step(1, "tool_start", KB, "2026-12-04T10:00:03Z"),
      step(1, "tool_failed", KB, "2026-12-04T10:00:05Z"),
    ];
    render(<ProposalSteps steps={failed} startedAt={STARTED} />);
    expect(rows().slice(0, 2)).toEqual(["Done: Reading your product description0:03", `Failed: ${KB}0:02`]);
  });

  it("tells a screen reader only the current step, in one short sentence; the list itself stays quiet", () => {
    const { rerender } = render(<ProposalSteps steps={steps()} startedAt={STARTED} />);
    expect(screen.getByRole("list", { name: "Steps" }).getAttribute("aria-live")).toBeNull();
    expect(screen.getByRole("status").textContent).toBe(`Now: ${WEB}`);

    rerender(<ProposalSteps steps={steps().slice(0, 2)} startedAt={STARTED} />);
    expect(screen.getByRole("status").textContent).toBe(`Now: ${THINK}`);
  });

  it("says no search ran when the scope gate stopped the run, not that none was found", () => {
    render(
      <ProposalSteps
        steps={steps().slice(0, 1)}
        startedAt={STARTED}
        readyAt="2026-12-04T10:00:07Z"
        outsideScope
      />,
    );
    expect(screen.getByRole("button", { name: /No search run/ })).toBeTruthy();
    expect(screen.queryByText(/No competitors found/)).toBeNull();
  });

  it("once the proposal is ready, folds the steps into one closed line that opens on click", () => {
    const done = [...steps(), step(2, "tool_done", WEB, "2026-12-04T10:01:12Z")];
    render(<ProposalSteps steps={done} startedAt={STARTED} readyAt="2026-12-04T10:01:40Z" competitors={3} />);
    const line = screen.getByRole("button", { name: /Found competitors/ });
    expect(line.textContent).toBe("Found competitors · 5 steps1:40");
    expect(line.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("list", { name: "Steps" })).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();

    act(() => line.click());
    expect(line.getAttribute("aria-expanded")).toBe("true");
    expect(rows().slice(-2)).toEqual([`Done: ${WEB}0:01`, `Done: ${THINK}0:28`]);
    act(() => vi.advanceTimersByTime(5000));
    expect(line.textContent).toBe("Found competitors · 5 steps1:40");
  });

  it("says when no competitor was found, and counts one step as one step", () => {
    render(<ProposalSteps steps={[]} startedAt={STARTED} readyAt="2026-12-04T10:00:20Z" competitors={0} />);
    expect(screen.getByRole("button").textContent).toBe("No competitors found · 1 step0:20");
  });

  it("once ready, a call whose end never arrived lasts until the proposal was ready, not until now", () => {
    render(
      <ProposalSteps steps={steps()} startedAt={STARTED} readyAt="2026-12-04T10:01:20Z" competitors={2} />,
    );
    act(() => screen.getByRole("button").click());
    expect(rows().at(-1)).toBe(`Done: ${WEB}0:09`);
  });
});

class FakeEventSource {
  static last: FakeEventSource | null = null;
  listeners = new Map<string, (e: MessageEvent) => void>();
  constructor(public url: string) {
    FakeEventSource.last = this;
  }
  addEventListener(type: string, fn: (e: MessageEvent) => void) {
    this.listeners.set(type, fn);
  }
  close() {}
  emit(type: string, data: unknown) {
    act(() => this.listeners.get(type)?.(new MessageEvent(type, { data: JSON.stringify(data) })));
  }
}

describe("useRunProgress with the proposal's steps", () => {
  beforeEach(() => {
    (globalThis as unknown as { EventSource: unknown }).EventSource = FakeEventSource;
  });

  it("keeps the main agent's steps apart from the claims' progress, once each", () => {
    const { result } = renderHook(() => useRunProgress("r1"));
    const source = FakeEventSource.last as FakeEventSource;
    const [start, done] = steps();
    source.emit("progress", start);
    source.emit("progress", done);
    source.emit("progress", done); // replayed after a reconnect
    expect(result.current.steps.map((s) => s.step)).toEqual(["tool_start", "tool_done"]);
    expect(result.current.events).toEqual([]);

    source.emit("end", { status: "awaiting_confirmation" });
    expect(result.current.ended).toBe("awaiting_confirmation");
  });

  it("keeps the proposal's steps while the founder confirms, with no second request; the search opens anew", () => {
    const { result, rerender } = renderHook(({ stage }) => useRunProgress("r1", stage), {
      initialProps: { stage: "proposal" },
    });
    const first = FakeEventSource.last as FakeEventSource;
    first.emit("progress", steps()[0]);
    first.emit("end", { status: "awaiting_confirmation" });

    rerender({ stage: "proposal" }); // the run now awaits confirmation
    expect(FakeEventSource.last).toBe(first);
    expect(result.current.steps).toHaveLength(1);

    rerender({ stage: "search" });
    expect(FakeEventSource.last).not.toBe(first);
    expect(result.current.steps).toEqual([]);
    expect(result.current.ended).toBeNull();
  });
});
