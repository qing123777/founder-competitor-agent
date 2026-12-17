import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AgentStepEvent, Claim, ProgressEvent } from "./api";
import { CheckRecord, REPLAY_MS } from "./CheckRecord";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const at = (s: number) => new Date(Date.UTC(2026, 11, 6, 10, 0, s)).toISOString();
const claim: Claim = {
  id: "c1",
  company: "Tidio",
  plan: "Starter",
  kind: "price",
  value_text: "$29 / month",
  quote: "q",
  label: "verified",
  reason: null,
  citation: 1,
  support_check: null,
  source: {
    id: 7,
    url: "https://tidio.com/pricing",
    source_type: "official",
    access_state: "readable",
    read_at: at(0),
    has_saved_page: true,
  },
};
const opening: AgentStepEvent = {
  id: 1,
  claim_id: null,
  tool_call: 1,
  step: "tool_start",
  agent: "main",
  caption: "Opening tidio.com/pricing",
  label: null,
  competitor: "Tidio",
  at: at(0),
};
const ev = (id: number, step: ProgressEvent["step"], s: number): ProgressEvent => ({
  id,
  claim_id: "c1",
  step,
  agent: step === "labelled" ? null : step === "found" ? "main" : "evaluator",
  caption: step,
  label: step === "labelled" ? "verified" : null,
  competitor: "Tidio",
  at: at(s),
});
const events = [ev(2, "found", 20), ev(3, "handed", 30), ev(4, "labelled", 80)];

const view = () =>
  render(
    <CheckRecord
      runId="r1"
      events={events}
      steps={[opening]}
      claims={[claim]}
      competitors={["Tidio"]}
      finishedAt={at(90)}
      loadSavedPage={async () => ""}
    />,
  );

describe("CheckRecord", () => {
  it("shows the finished check with its time taken, and every fact with its label", () => {
    view();
    const how = screen.getByRole("region", { name: "How the check worked" });
    expect(within(how).getByRole("timer", { name: "Time taken" }).textContent).toBe("1:30");
    const facts = screen.getByRole("region", { name: "What was checked" });
    expect(within(facts).getByText("$29 / month")).toBeTruthy();
    expect(within(facts).getByText("verified")).toBeTruthy();
    expect(screen.queryByText("Your results are ready")).toBeNull();
  });

  it("replays the run's own events at speed, then shows the finished check again", () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
    view();
    fireEvent.click(screen.getByRole("button", { name: "Replay the check" }));
    expect(screen.getByRole("button", { name: "Replaying…" })).toHaveProperty("disabled", true);
    act(() => {
      vi.advanceTimersByTime(REPLAY_MS / 2);
    });
    // Half way, the fact is found but not yet labelled, and the clock shows the run's own time then.
    const clockNow = screen.getByRole("timer", { name: "Time taken" }).textContent;
    expect(clockNow).not.toBe("1:30");
    act(() => {
      vi.advanceTimersByTime(REPLAY_MS);
    });
    expect(screen.getByRole("button", { name: "Replay the check" })).toHaveProperty("disabled", false);
    expect(screen.getByRole("timer", { name: "Time taken" }).textContent).toBe("1:30");
  });
});
