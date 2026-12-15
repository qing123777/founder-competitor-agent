import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RunUsage as Usage } from "./api";
import { hasUsage, RunUsage, shortCount } from "./RunUsage";

const USAGE: Usage = {
  models: [
    {
      name: "private/nvidia/nemotron-3.5-super-120b-a12b",
      calls: 12,
      input_tokens: 41_200,
      output_tokens: 3_100,
    },
    { name: "llama-3.3-70b", calls: 2, input_tokens: 5_000, output_tokens: 700 },
  ],
  tools: [
    { name: "record_claim", calls: 9 },
    { name: "check_support", calls: 9 },
    { name: "open_page", calls: 3 },
  ],
  services: { searches: 4, pages: 6, scrapfly: 1, wayback: 0, nli: 9, rates: 1 },
};

const EMPTY: Usage = {
  models: [],
  tools: [],
  services: { searches: 0, pages: 0, scrapfly: 0, wayback: 0, nli: 0, rates: 0 },
};

const START = "2026-12-06T10:00:00Z";
const END = "2026-12-06T10:03:07Z";

describe("RunUsage", () => {
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("folds to one line of totals: model calls, tokens, tool calls and the run's time", () => {
    const { container } = render(<RunUsage usage={USAGE} since={START} until={END} />);
    const details = container.querySelector("details");
    expect(details?.open).toBe(false);
    const summary = container.querySelector("summary");
    // The same span as the run's results banner: from the same start to the run's end.
    expect(summary?.textContent).toBe("Usage · 14 model calls · 50k tokens · 21 tool calls · 3:07");
  });

  it("on a run from before counting, says the numbers are its later follow-ups only, with no run time", () => {
    const { container } = render(<RunUsage usage={{ ...USAGE, partial: true }} since={START} until={END} />);
    expect(container.querySelector("summary")?.textContent).toBe(
      "Usage · 14 model calls · 50k tokens · 21 tool calls · follow-ups only",
    );
    expect(container.textContent).toContain("started before usage was counted");
  });

  it("counts the time on while the run goes on, never back", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-06T10:00:05Z"));
    const { container } = render(<RunUsage usage={USAGE} since={START} until={null} />);
    expect(container.querySelector("summary")?.textContent).toMatch(/· 0:05$/);
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(container.querySelector("summary")?.textContent).toMatch(/· 0:08$/);
  });

  it("opens to models, tools and outside services, each in its own table", () => {
    const { container } = render(<RunUsage usage={USAGE} since={START} until={END} />);
    fireEvent.click(container.querySelector("summary") as HTMLElement);

    const models = screen.getByRole("table", { name: "Models" });
    const first = within(models).getAllByRole("row")[1];
    expect(
      within(first)
        .getAllByRole("cell")
        .map((c) => c.textContent),
    ).toEqual(["nemotron-3.5-super-120b-a12b", "12", "41,200", "3,100"]);
    const tools = screen.getByRole("table", { name: "Tools" });
    expect(within(tools).getByRole("row", { name: "record_claim 9" })).toBeTruthy();
    const services = screen.getByRole("table", { name: "Outside services" });
    expect(within(services).getByRole("row", { name: "Searches 4" })).toBeTruthy();
    expect(within(services).getByRole("row", { name: "Through Scrapfly 1" })).toBeTruthy();
    expect(within(services).getByRole("row", { name: "Exchange-rate calls 1" })).toBeTruthy();
    expect(screen.getByText("All on free tiers. Saved with the run.")).toBeTruthy();
  });

  it("says so when a table has nothing yet", () => {
    const onlyAPage: Usage = { ...EMPTY, services: { ...EMPTY.services, pages: 1 } };
    const { container } = render(<RunUsage usage={onlyAPage} since={START} until="2026-12-06T10:00:02Z" />);
    expect(container.querySelector("summary")?.textContent).toBe(
      "Usage · 0 model calls · 0 tokens · 0 tool calls · 0:02",
    );
    fireEvent.click(container.querySelector("summary") as HTMLElement);
    expect(screen.getAllByText("None yet").length).toBe(2);
  });

  it("is shown once the run has used anything, whatever its state", () => {
    expect(hasUsage(undefined)).toBe(false);
    expect(hasUsage(EMPTY)).toBe(false);
    expect(hasUsage({ ...EMPTY, services: { ...EMPTY.services, rates: 1 } })).toBe(true);
    expect(hasUsage(USAGE)).toBe(true);
  });

  it("writes large counts short", () => {
    expect([
      shortCount(1),
      shortCount(999),
      shortCount(1_000),
      shortCount(12_340),
      shortCount(1_250_000),
    ]).toEqual(["1", "999", "1k", "12k", "1.3M"]);
  });
});
