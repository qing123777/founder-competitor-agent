import { act, cleanup, fireEvent, render, renderHook, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentStepEvent, Claim, ProgressEvent, ProgressStep } from "./api";
import { DWELL_MS, FOLD_MS, RunProgress, WRAP_MS } from "./RunProgress";
import { useRunProgress } from "./useRunProgress";

const NOW = Date.UTC(2026, 11, 6, 10, 1, 0);
const at = (s: number) => new Date(Date.UTC(2026, 11, 6, 10, 0, s)).toISOString();
const AGENT = { found: "main", handed: "evaluator", checking: "evaluator", sentback: "main", labelled: null };
let nextId = 1;
const ev = (
  claim: string,
  step: ProgressStep,
  caption: string = step,
  label: ProgressEvent["label"] = null,
  competitor = "Tidio",
): ProgressEvent => ({
  id: nextId++,
  claim_id: claim,
  step,
  agent: AGENT[step] as ProgressEvent["agent"],
  caption,
  label,
  competitor,
  at: at(55),
});
const step = (call: number, kind: AgentStepEvent["step"], caption: string, s = 0): AgentStepEvent => ({
  id: nextId++,
  claim_id: null,
  tool_call: call,
  step: kind,
  agent: "main",
  caption,
  label: null,
  competitor: "Tidio",
  at: at(s),
});
const claim = (id: string, value_text: string, label: Claim["label"] = null): Claim => ({
  id,
  company: "Tidio",
  plan: "Starter",
  kind: "price",
  value_text,
  quote: "q",
  label,
  reason: null,
  citation: Number(id.slice(1)),
  support_check: null,
  source: {
    id: 7,
    url: "https://tidio.com/pricing",
    source_type: "official",
    access_state: "readable",
    read_at: at(0),
    has_saved_page: true,
  },
});

const opening = () => [
  step(1, "tool_start", "Opening tidio.com/pricing", 10),
  step(1, "tool_done", "Opening tidio.com/pricing", 11),
  step(2, "tool_start", "Reading tidio.com/pricing", 12),
];
const competitors = ["Tidio", "Hay"];
const station = (name: RegExp) => screen.getByRole("heading", { name }).parentElement as HTMLElement;
const line = () =>
  within(station(/2\. Checks each one/)).getByText("Waiting in line").nextSibling as HTMLElement;
const loadSavedPage = async () => "Starter: $29 per month, billed monthly.";

describe("RunProgress", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("shows what the main agent does before any fact exists, each competitor's step, and the time", () => {
    render(<RunProgress events={[]} steps={opening()} claims={[]} competitors={competitors} />);

    const view = screen.getByRole("region", { name: "Live progress" });
    expect(view.textContent).toContain("Main agent Reading tidio.com/pricing");
    expect(view.textContent).toContain("Evaluator agent Waiting for the first fact");
    expect(screen.getByRole("timer", { name: "Elapsed time" }).textContent).toBe("0:50"); // since 10:00:10
    const cards = within(screen.getByRole("list", { name: "Competitors" })).getAllByRole("listitem");
    expect(cards.map((c) => c.textContent)).toEqual(["Tidio0/0 checkedReading", "HayWaiting"]);
    expect(cards[0].getAttribute("aria-current")).toBe("step");
    expect(screen.getByRole("status").textContent).toBe("Now: Reading tidio.com/pricing");
  });

  it("shows a founder how far the run is and each price found so far with where its check stands", () => {
    const events = [ev("c1", "found"), ev("c1", "handed"), ev("c1", "checking"), ev("c2", "found")];
    const claims = [claim("c1", "$29 / month"), claim("c2", "$49 / month")];
    render(<RunProgress events={events} steps={opening()} claims={claims} competitors={competitors} />);

    expect(screen.getByText(/0 of 2 competitors done/)).toBeTruthy();
    expect(screen.getByRole("progressbar", { name: "Competitors done" })).toBeTruthy();
    const table = screen.getByRole("table", { name: "Prices found so far" });
    const rows = within(table)
      .getAllByRole("row")
      .slice(1)
      .map((r) => r.textContent);
    expect(rows).toEqual(["TidioStarter$29 / monthBeing checked", "TidioStarter$49 / monthFound"]);

    // How the agents work is shown, and folds away on request.
    const how = screen.getByRole("button", { name: /How it works/ });
    expect(how.getAttribute("aria-expanded")).toBe("true");
    act(() => how.click());
    expect(screen.queryByRole("heading", { name: /1\. Finds facts/ })).toBeNull();
  });

  it("keeps a blocked competitor visible with an apology and the access reason", () => {
    const reason = "Sorry, we couldn't check this product: the site's robots.txt blocked access.";
    const blocked = { ...step(0, "competitor_done", reason), tool_call: null };
    render(<RunProgress events={[]} steps={[blocked]} claims={[]} competitors={competitors} />);

    const cards = within(screen.getByRole("list", { name: "Competitors" })).getAllByRole("listitem");
    expect(cards[0].textContent).toContain("Tidio");
    expect(cards[0].textContent).toContain(reason);
  });

  it("stops the live timer while the server is out of reach, and counts on once it is back (#48)", () => {
    const view = (paused: boolean) => (
      <RunProgress events={[]} steps={opening()} claims={[]} competitors={competitors} paused={paused} />
    );
    const { rerender } = render(view(true));
    const timer = () => screen.getByRole("timer", { name: "Elapsed time" }).textContent;
    act(() => vi.advanceTimersByTime(5000));
    expect(timer()).toBe("0:50");
    rerender(view(false));
    act(() => vi.advanceTimersByTime(1000));
    expect(timer()).toBe("0:56");
  });

  it("moves a fact from the tray to the line, onto the desk, and into its cell of the table", () => {
    const steps = opening();
    const claims = [claim("c1", "$29 / month")];
    const events = [ev("c1", "found", "Found a price: $29 / month")];
    const view = (e: ProgressEvent[], c = claims) => (
      <RunProgress events={[...e]} steps={steps} claims={c} competitors={competitors} />
    );
    const { rerender } = render(view(events));
    expect(within(station(/1\. Finds facts/)).getByRole("button").textContent).toBe(
      "Tidio · StarterPlan price$29 / month",
    );

    events.push(ev("c1", "handed"));
    rerender(view(events));
    expect(line().textContent).toContain("$29 / month");
    expect(screen.getByText("handed 1")).toBeTruthy();

    events.push(ev("c1", "checking"));
    rerender(view(events));
    const desk = within(station(/2\. Checks each one/)).getByRole("button", { name: /being checked/ });
    expect(within(desk).getByText("checking")).toBeTruthy();
    expect(screen.getByRole("status").textContent).toBe(
      "The evaluator agent is checking a fact on the saved page.",
    );

    // The label is stamped on while the slip is still on the desk, then it lands in the table.
    events.push(ev("c1", "labelled", "Verified", "verified"));
    rerender(view(events, [claim("c1", "$29 / month", "verified")]));
    expect(within(station(/2\. Checks each one/)).getByRole("button", { name: /verified/ })).toBeTruthy();
    act(() => {
      vi.advanceTimersByTime(DWELL_MS + 50);
    });
    const table = within(station(/3\. Your evidence table/));
    const row = table.getByRole("row", { name: /Plan price/ });
    expect(
      within(row).getByRole("button", {
        name: "Tidio Starter, plan price: $29 / month. verified. Open its source",
      }),
    ).toBeTruthy();
    expect(table.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Fact", "Tidio", "Hay"]);
    expect(screen.getByText("landed 1")).toBeTruthy();
    expect(screen.getByText("1/1 checked")).toBeTruthy();
  });

  it("shows a sent-back fact dashed with the evaluator agent's reason, back in the main agent's tray", () => {
    const events = [ev("c1", "found"), ev("c1", "handed"), ev("c1", "checking")];
    const claims = [claim("c1", "$15 / month")];
    const { rerender } = render(<RunProgress events={events} claims={claims} competitors={competitors} />);
    rerender(
      <RunProgress
        events={[...events, ev("c1", "sentback", "Sent back: $15 is the yearly price")]}
        claims={claims}
        competitors={competitors}
      />,
    );
    act(() => {
      vi.advanceTimersByTime(DWELL_MS + 50);
    });
    const slip = within(station(/1\. Finds facts/)).getByRole("button", { name: /sent back/ });
    expect(slip.textContent).toContain("Sent back: $15 is the yearly price");
    expect(slip.className).toContain("border-dashed");
    expect(screen.getByText("sent back 1")).toBeTruthy();
  });

  it("shows at most three facts waiting in line, and how many more wait", () => {
    const ids = ["c1", "c2", "c3", "c4", "c5"];
    const events = ids.flatMap((id) => [ev(id, "found"), ev(id, "handed")]);
    const claims = ids.map((id) => claim(id, `$${id.slice(1)} / month`));
    render(<RunProgress events={events} claims={claims} competitors={competitors} />);
    expect(within(line()).getAllByRole("button")).toHaveLength(3);
    expect(line().textContent).toContain("+2 more waiting");
  });

  it("opens a fact's source in the citation panel from its cell", async () => {
    const events = [ev("c1", "found"), ev("c1", "labelled", "Verified", "verified")];
    render(
      <RunProgress
        events={events}
        claims={[claim("c1", "$29 / month", "verified")]}
        competitors={competitors}
        loadSavedPage={loadSavedPage}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /plan price: \$29 \/ month/ }));
    await act(async () => {});
    // The saved page sits in its fold, open it as a click on the summary would.
    const fold = screen.getByText("Our saved copy of the page").closest("details") as HTMLDetailsElement;
    fold.open = true;
    fireEvent(fold, new Event("toggle"));
    expect(screen.getByRole("dialog").textContent).toContain("Starter: $29 per month, billed monthly.");
  });

  it("shows a finished run as one results banner, with no animation when it was over before the page opened", () => {
    const steps = opening(); // from 10:00:10
    const events = [
      ev("c1", "found"),
      ev("c1", "handed"),
      ev("c1", "checking"),
      ev("c1", "sentback", "Sent back: x"),
      { ...ev("c1", "labelled", "Verified", "verified"), at: at(95) },
    ];
    render(
      <RunProgress
        events={events}
        steps={steps}
        claims={[claim("c1", "$29 / month", "verified")]}
        competitors={competitors}
        done
      />,
    );
    const view = screen.getByRole("region", { name: "Live progress" });
    expect(view.textContent).toBe(
      "Your results are ready1 fact checked in 1:25See your resultsRun finished.",
    );
    expect(within(view).queryByRole("table")).toBeNull();
    expect(within(view).queryByText("Wrapping up your results…")).toBeNull();
  });

  it("wraps up, then folds the stage, then shows the results banner when the run ends on the page", () => {
    const events = [ev("c1", "found"), ev("c1", "handed"), ev("c1", "checking")];
    const props = { steps: opening(), claims: [claim("c1", "$29 / month")], competitors };
    const { rerender } = render(<RunProgress events={events} {...props} />);
    const done = [...events, { ...ev("c1", "labelled", "Verified", "verified"), at: at(95) }];
    rerender(<RunProgress events={done} {...props} done />);
    const view = screen.getByRole("region", { name: "Live progress" });
    // The stage stays while the last facts land; a screen reader already hears that the run finished.
    expect(within(view).getByText("Wrapping up your results…")).toBeTruthy();
    expect(within(view).getAllByRole("table").length).toBeGreaterThan(0);
    expect(within(view).getByText("Run finished.")).toBeTruthy();
    act(() => vi.advanceTimersByTime(WRAP_MS));
    expect(within(view).getByText("Wrapping up your results…")).toBeTruthy();
    act(() => vi.advanceTimersByTime(FOLD_MS));
    expect(within(view).queryByText("Wrapping up your results…")).toBeNull();
    expect(within(view).getByText("Your results are ready")).toBeTruthy();
    expect(within(view).queryByRole("table")).toBeNull();
  });

  it("goes straight to the results banner under prefers-reduced-motion", () => {
    const matchMedia = vi.fn((query: string) => ({ matches: query.includes("reduce") }) as MediaQueryList);
    vi.stubGlobal("matchMedia", matchMedia);
    try {
      const { rerender } = render(<RunProgress events={[]} claims={[]} />);
      rerender(<RunProgress events={[]} claims={[]} done />);
      expect(screen.queryByText("Wrapping up your results…")).toBeNull();
      expect(screen.getByText("Your results are ready")).toBeTruthy();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("counts the summary from where the live timer counted to when the run really ended", () => {
    const steps = opening(); // the timer counts from 10:00:10
    const scroll = vi.fn();
    const matrix = document.createElement("section");
    matrix.id = "evidence-matrix";
    matrix.scrollIntoView = scroll;
    document.body.append(matrix);
    render(<RunProgress events={[]} steps={steps} claims={[]} done finishedAt={at(130)} />);
    // A direction question kept the run waiting after its last step: the wait counts.
    expect(screen.getByText("0 facts checked in 2:00")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "See your results" }));
    expect(scroll).toHaveBeenCalled();
    matrix.remove();
  });

  it("hands See your results to the page, which shows every fact before scrolling", () => {
    const onSeeEvidence = vi.fn();
    render(<RunProgress events={[]} claims={[]} done finishedAt={null} onSeeEvidence={onSeeEvidence} />);
    fireEvent.click(screen.getByRole("button", { name: "See your results" }));
    expect(onSeeEvidence).toHaveBeenCalledOnce();
  });

  it("says what the empty tray and desk wait for once facts exist", () => {
    const events = [ev("c1", "found"), ev("c1", "handed")];
    render(<RunProgress events={events} claims={[claim("c1", "$29 / month")]} competitors={competitors} />);
    expect(within(station(/1\. Finds facts/)).getByText("Looking for the next fact")).toBeTruthy();
    expect(within(station(/2\. Checks each one/)).getByText("Waiting for an evaluator agent")).toBeTruthy();
  });

  it("tells a screen reader the current step in one line, with no live region chatter", () => {
    const { container, rerender } = render(<RunProgress events={[]} claims={[]} />);
    expect(container.querySelectorAll("[aria-live]")).toHaveLength(0);
    expect(screen.getAllByRole("status")).toHaveLength(1);
    const status = screen.getByRole("status");
    expect(status.textContent).toBe("Starting: the main agent is opening the pricing pages.");
    const events = [ev("c1", "found"), ev("c1", "handed"), ev("c1", "checking")];
    rerender(<RunProgress events={events} claims={[]} />);
    const node = status.firstChild;
    const more = [ev("c2", "found"), ev("c2", "handed"), ev("c2", "checking")];
    rerender(<RunProgress events={[...events, ...more]} claims={[]} />);
    expect(status.firstChild).toBe(node); // the same step for another fact: nothing new to read out
    rerender(<RunProgress events={events} claims={[]} done />);
    expect(status.textContent).toBe("Run finished.");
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

    const found = ev("c1", "found");
    const handed = ev("c1", "handed");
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
