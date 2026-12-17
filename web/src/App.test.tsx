import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import type { AgentStepEvent, ProgressEvent, Run } from "./api";

// The run page as a whole, on a stubbed run: where each part sits, and where a failure shows.
const state = vi.hoisted(() => ({
  run: null as Run | null,
  steps: [] as AgentStepEvent[],
  events: [] as ProgressEvent[],
}));

vi.mock("./useRun", () => ({
  useRun: () => ({ run: state.run, setRun: vi.fn(), error: null, reconnecting: false, reload: vi.fn() }),
}));
vi.mock("./useRunProgress", async (original) => ({
  ...(await original<typeof import("./useRunProgress")>()),
  useRunProgress: () => ({ events: state.events, steps: state.steps, ended: null }),
}));
vi.mock("./api", async (original) => ({
  ...(await original<typeof import("./api")>()),
  listRuns: vi.fn(async () => []),
  getReview: vi.fn(async () => ({
    checkpoint: null,
    followups: [],
    unit_prices: [],
    ranges: [],
    cards: [],
    currency: null,
    currencies: [],
  })),
  confirmCompetitors: vi.fn(async () => {
    throw new TypeError("Failed to fetch");
  }),
}));

const step: AgentStepEvent = {
  id: 1,
  claim_id: null,
  tool_call: 1,
  step: "tool_start",
  agent: "main",
  caption: "Opening tidio.com/pricing",
  label: null,
  competitor: "Tidio",
  at: "2026-12-14T10:00:10Z",
};

const run = (over: Partial<Run>): Run => ({
  id: "r1",
  status: "done",
  product_description: "An AI support agent for small SaaS teams",
  error: null,
  started_at: "2026-12-14T10:00:00Z",
  finished_at: "2026-12-14T10:05:00Z",
  claims: [],
  competitors: [{ name: "Tidio", pricing_url: "https://www.tidio.com/pricing/" }],
  usage: {
    models: [{ name: "openai/gpt-oss-120b:free", calls: 3, input_tokens: 1200, output_tokens: 300 }],
    tools: [],
    services: { searches: 0, pages: 0, scrapfly: 0, wayback: 0, nli: 0, rates: 0 },
  },
  ...over,
});

const comesFirst = (a: Element, b: Element) =>
  Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe("the run page", () => {
  beforeEach(() => {
    window.location.hash = "#/runs/r1";
    state.steps = [step];
  });
  afterEach(() => {
    state.events = [];
    cleanup();
    localStorage.clear();
  });

  it("puts the usage card at the end of a finished run, after the follow-ups", async () => {
    state.run = run({});
    state.events = [{ ...step, id: 2, claim_id: "c1", step: "found", caption: "Found a price" }];
    render(<App />);
    const followUps = await screen.findByRole("region", { name: "Follow-up questions" });
    const usage = screen.getByText("Usage");
    expect(comesFirst(followUps, usage)).toBe(true);
    // The results page holds no check view and no results banner: those are page 2's (owner, 2026-12-17).
    expect(screen.queryByRole("region", { name: "Live progress" })).toBeNull();
    expect(screen.queryByText("Your results are ready")).toBeNull();
  });

  it("gives a finished run a page per stage, opened from the step bar and the pager", async () => {
    state.run = run({
      proposal: {
        product_tags: [],
        note: null,
        proposed_at: "2026-12-14T10:00:05Z",
        competitors: [
          {
            name: "Tidio",
            origin: "web search",
            website: "https://www.tidio.com/",
            pricing_url: "https://www.tidio.com/pricing/",
            what_it_does: "AI support chat",
            tags: [],
            overlap: [],
          },
        ],
        alternatives: [],
      },
    });
    state.events = [{ ...step, id: 2, claim_id: "c1", step: "found", caption: "Found a price" }];
    render(<App />);
    // Results by default, with their own sections and the way on to nothing, back to the check.
    const bar = screen.getByRole("navigation", { name: "On this page" });
    expect(
      within(bar)
        .getAllByRole("button")
        .map((b) => b.getAttribute("aria-label") ?? b.textContent),
    ).toHaveLength(4);
    expect(screen.getByText(/^For:/).textContent).toContain("1 competitors");
    const pages = screen.getByRole("navigation", { name: "Pages" });
    expect(within(pages).getAllByRole("button")).toHaveLength(1);

    fireEvent.click(within(pages).getByRole("button", { name: /Check prices/ }));
    expect(window.location.hash).toBe("#/runs/r1/2");
    await screen.findByRole("region", { name: "How the check worked" });
    expect(screen.getByRole("button", { name: "Replay the check" })).toBeTruthy();
    expect(screen.getByRole("region", { name: "What was checked" })).toBeTruthy();

    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Run stages" })).getByRole("button", {
        name: "Choose competitors",
      }),
    );
    expect(window.location.hash).toBe("#/runs/r1/1");
    const proposal = await screen.findByRole("region", { name: "Competitor proposal" });
    // Read-only: the run has priced these.
    expect(within(proposal).queryByRole("button", { name: "Confirm competitors" })).toBeNull();
    expect(within(proposal).queryByRole("button", { name: /Replace|Remove|More candidates/ })).toBeNull();
    expect(within(proposal).getByText(/You confirmed these 1 at .*start a new run/)).toBeTruthy();
  });

  it("keeps the usage card under the stage while the run goes on, with the question above the stage", () => {
    state.run = run({
      status: "running",
      finished_at: null,
      pending_question: {
        id: 1,
        question: "Should the search include Tidio's Lyro plan?",
        options: ["Include Lyro", "Only the main plans"],
        asked_by: "main agent",
      },
    });
    render(<App />);
    const question = screen.getByRole("heading", { name: "Should the search include Tidio's Lyro plan?" });
    const stage = screen.getByRole("region", { name: "Live progress" });
    expect(comesFirst(question, stage)).toBe(true);
    expect(comesFirst(stage, screen.getByText("Usage"))).toBe(true);
  });

  it("shows a failed confirm under the Confirm button, not at the top of the page", async () => {
    state.run = run({
      status: "awaiting_confirmation",
      finished_at: null,
      proposal: {
        product_tags: [],
        note: null,
        competitors: [
          {
            name: "Tidio",
            origin: "web search",
            website: "https://www.tidio.com/",
            pricing_url: "https://www.tidio.com/pricing/",
            what_it_does: "AI customer service chatbot software",
            tags: [],
            overlap: [],
          },
        ],
      },
    });
    render(<App />);
    const proposal = screen.getByRole("region", { name: "Competitor proposal" });
    fireEvent.click(within(proposal).getByRole("button", { name: "Confirm competitors" }));
    const alert = await within(proposal).findByRole("alert");
    expect(alert.textContent).toMatch(/^Could not confirm the competitors: the server did not answer/);
    expect(screen.getAllByRole("alert")).toHaveLength(1);
  });
});
