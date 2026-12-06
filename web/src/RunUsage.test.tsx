import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { RunUsage as Usage } from "./api";
import { RunUsage, shortCount } from "./RunUsage";

const USAGE: Usage = {
  models: [
    { name: "openai/gpt-oss-120b:free", calls: 12, input_tokens: 41_200, output_tokens: 3_100 },
    { name: "llama-3.3-70b", calls: 2, input_tokens: 5_000, output_tokens: 700 },
  ],
  tools: [
    { name: "record_claim", calls: 9 },
    { name: "check_support", calls: 9 },
    { name: "open_page", calls: 3 },
  ],
  services: { searches: 4, pages: 6, scrapfly: 1, wayback: 0, nli: 9, rates: 1 },
  seconds: 187.4,
};

describe("RunUsage", () => {
  afterEach(cleanup);

  it("folds to one line of totals: model calls, tokens, tool calls and the run's time", () => {
    const { container } = render(<RunUsage usage={USAGE} />);
    const details = container.querySelector("details");
    expect(details?.open).toBe(false);
    const summary = container.querySelector("summary");
    expect(summary?.textContent).toBe("Usage · 14 model calls · 50k tokens · 21 tool calls · 3:07");
  });

  it("opens to models, tools and outside services, each in its own table", () => {
    const { container } = render(<RunUsage usage={USAGE} />);
    fireEvent.click(container.querySelector("summary") as HTMLElement);

    const models = screen.getByRole("table", { name: "Models" });
    const first = within(models).getAllByRole("row")[1];
    expect(
      within(first)
        .getAllByRole("cell")
        .map((c) => c.textContent),
    ).toEqual(["openai/gpt-oss-120b:free", "12", "41,200", "3,100"]);
    const tools = screen.getByRole("table", { name: "Tools" });
    expect(within(tools).getByRole("row", { name: "record_claim 9" })).toBeTruthy();
    const services = screen.getByRole("table", { name: "Outside services" });
    expect(within(services).getByRole("row", { name: "Searches 4" })).toBeTruthy();
    expect(within(services).getByRole("row", { name: "Through Scrapfly 1" })).toBeTruthy();
    expect(within(services).getByRole("row", { name: "Exchange-rate calls 1" })).toBeTruthy();
    expect(screen.getByText("All on free tiers. Saved with the run.")).toBeTruthy();
  });

  it("says so when the run has used nothing yet", () => {
    const empty: Usage = {
      models: [],
      tools: [],
      services: { searches: 0, pages: 0, scrapfly: 0, wayback: 0, nli: 0, rates: 0 },
      seconds: 2,
    };
    const { container } = render(<RunUsage usage={empty} />);
    expect(container.querySelector("summary")?.textContent).toBe(
      "Usage · 0 model calls · 0 tokens · 0 tool calls · 0:02",
    );
    fireEvent.click(container.querySelector("summary") as HTMLElement);
    expect(screen.getAllByText("None yet").length).toBe(2);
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
