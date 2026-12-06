import { act, cleanup, fireEvent, render, renderHook, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { Claim, ProgressEvent, ProgressStep } from "./api";
import { RunProgress } from "./RunProgress";
import { useRunProgress } from "./useRunProgress";

const AGENT = { found: "main", handed: "evaluator", checking: "evaluator", sentback: "main", labelled: null };
let nextId = 1;
const ev = (claim: string, step: ProgressStep, caption: string, label: ProgressEvent["label"] = null) => ({
  id: nextId++,
  claim_id: claim,
  step,
  agent: AGENT[step] as ProgressEvent["agent"],
  caption,
  label,
  at: "2026-11-23T10:00:00Z",
});

// A scripted run: c1 is verified; c2 is sent back once, then found again and still being checked.
const script = (): ProgressEvent[] => [
  ev("c1", "found", "Found a price: $49 / seat"),
  ev("c2", "found", "Found a price: $99 / month"),
  ev("c1", "handed", "Handed to the evaluator agent"),
  ev("c2", "handed", "Handed to the evaluator agent"),
  ev("c1", "checking", "Checking the quote on the saved page…"),
  ev("c2", "checking", "Checking the quote on the saved page…"),
  ev("c1", "labelled", "Verified", "verified"),
  ev("c2", "sentback", "Sent back: quote not on the page"),
];

describe("RunProgress", () => {
  afterEach(cleanup);

  it("shows each claim's current step, the agent holding it, and its final label", () => {
    render(<RunProgress events={script()} claims={[]} />);
    const view = screen.getByRole("region", { name: "Live progress" });
    const [c1, c2] = within(view).getAllByRole("listitem");

    expect(within(c1).getByText("Verified")).toBeTruthy();
    expect(within(c1).getByText("verified")).toBeTruthy();
    expect(within(c1).getByText("Done")).toBeTruthy();
    expect(within(c2).getByText("Sent back: quote not on the page")).toBeTruthy();
    expect(within(c2).getByText("Main agent")).toBeTruthy();
  });

  it("shows a send-back as a return arrow and a hand-over as a forward arrow", () => {
    const events = script();
    const { rerender } = render(<RunProgress events={events.slice(0, 6)} claims={[]} />);
    expect(screen.getAllByRole("img", { name: "Handed to the evaluator agent" })).toHaveLength(2);

    rerender(<RunProgress events={events} claims={[]} />);
    expect(screen.getByRole("img", { name: "Sent back to the main agent" }).textContent).toBe("←");
  });

  it("tells two claims of one company apart by their plan and value", () => {
    const claim = (id: string, plan: string, value_text: string) =>
      ({ id, company: "Tidio", plan, kind: "price", value_text }) as Claim;
    render(
      <RunProgress
        events={[
          ev("c1", "labelled", "Labelled verified", "verified"),
          ev("c2", "labelled", "Labelled verified", "verified"),
        ]}
        claims={[claim("c1", "Starter", "$29 / month"), claim("c2", "Growth", "$59 / month")]}
      />,
    );
    const [c1, c2] = screen.getAllByRole("listitem").map((li) => li.textContent);
    expect(c1).toContain("Starter: $29 / month");
    expect(c2).toContain("Growth: $59 / month");
    expect(c1).not.toBe(c2);
  });

  it("tells a screen reader the current step in plain words, changing only when the step changes", () => {
    const events = script(); // ..., c1 checking, c2 checking, c1 labelled, c2 sentback
    const { container, rerender } = render(<RunProgress events={[]} claims={[]} />);
    expect(container.querySelectorAll("[aria-live]")).toHaveLength(0);
    const status = screen.getByRole("status");
    expect(status.textContent).toBe("Starting: the main agent is reading the pricing pages.");

    rerender(<RunProgress events={events.slice(0, 5)} claims={[]} />);
    expect(status.textContent).toBe("The evaluator agent is checking a quote on the saved page.");
    // A second claim at the same step leaves the line as it was, so nothing is read out again.
    const node = status.firstChild;
    rerender(<RunProgress events={events.slice(0, 6)} claims={[]} />);
    expect(status.textContent).toBe("The evaluator agent is checking a quote on the saved page.");
    expect(status.firstChild).toBe(node);
    expect(status.textContent).not.toMatch(/\d/);

    rerender(<RunProgress events={events} claims={[]} />);
    expect(status.textContent).toBe("The evaluator agent sent a claim back to the main agent.");
    rerender(<RunProgress events={events} claims={[]} done />);
    expect(status.textContent).toBe("Run finished.");
  });

  it("opens a claim's steps when it is clicked", () => {
    render(<RunProgress events={script()} claims={[]} />);
    fireEvent.click(screen.getByRole("button", { name: /Sent back: quote not on the page/ }));

    const details = screen.getByRole("dialog", { name: "Claim c2" });
    expect(
      within(details)
        .getAllByRole("listitem")
        .map((li) => li.textContent),
    ).toEqual([
      "Found a price: $99 / month",
      "→ Handed to the evaluator agent",
      "Checking the quote on the saved page…",
      "← Sent back: quote not on the page",
    ]);
  });
});

class FakeEventSource {
  static last: FakeEventSource | null = null;
  listeners = new Map<string, (e: MessageEvent) => void>();
  closed = false;
  constructor(public url: string) {
    FakeEventSource.last = this;
  }
  addEventListener(type: string, fn: (e: MessageEvent) => void) {
    this.listeners.set(type, fn);
  }
  close() {
    this.closed = true;
  }
  emit(type: string, data: unknown) {
    act(() => this.listeners.get(type)?.(new MessageEvent(type, { data: JSON.stringify(data) })));
  }
}

describe("useRunProgress", () => {
  beforeEach(() => {
    (globalThis as unknown as { EventSource: unknown }).EventSource = FakeEventSource;
  });

  it("collects progress events from the run's stream, once each, and closes it when the run ends", () => {
    const { result } = renderHook(() => useRunProgress("r1"));
    const source = FakeEventSource.last as FakeEventSource;
    expect(source.url).toBe("/api/runs/r1/progress");

    const [found, , handed] = script();
    source.emit("progress", found);
    source.emit("progress", handed);
    source.emit("progress", handed); // replayed after a reconnect
    expect(result.current.events.map((e) => e.step)).toEqual(["found", "handed"]);
    expect(result.current.ended).toBeNull();

    source.emit("end", { status: "done" });
    expect(result.current.ended).toBe("done");
    expect(source.closed).toBe(true);
  });
});
