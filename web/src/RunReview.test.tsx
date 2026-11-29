import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { FollowUp, Review, UnitPrice } from "./api";
import { type ReviewApi, RunReview } from "./RunReview";

const followUp = (over: Partial<FollowUp>): FollowUp => ({
  id: "f1",
  question: "How does Fernly charge?",
  kind: "answer",
  answer: "Per seat on its Pro plan.",
  citations: [1],
  new_run_id: null,
  ...over,
});

function fakeApi(review: Review, reply: FollowUp = followUp({})): ReviewApi {
  return {
    getReview: vi.fn(async () => review),
    checkIn: vi.fn(async (_id: string, decision: string | null) => ({
      decision,
      reviewed_at: "2026-11-22T10:00:00Z",
    })),
    askFollowUp: vi.fn(async () => reply),
  };
}

const unitPrice = (over: Partial<UnitPrice>): UnitPrice => ({
  company: "Fernly",
  plan: "Pro",
  currency: "$",
  low: "0.049",
  high: "0.049",
  working: "monthly price $49 ÷ 1000 conversation included = $0.049 per conversation",
  claim_ids: ["c1", "c2"],
  citations: [1, 2],
  unknown: null,
  ...over,
});

describe("RunReview", () => {
  afterEach(cleanup);

  it("waits at the human checkpoint until the founder presses I've reviewed this", async () => {
    const api = fakeApi({ checkpoint: null, followups: [], unit_prices: [], ranges: [] });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const checkpoint = await screen.findByRole("region", { name: "Human checkpoint" });
    expect(within(checkpoint).getByText(/never suggests a price/)).toBeTruthy();
    fireEvent.click(within(checkpoint).getByRole("button", { name: "I've reviewed this" }));

    expect(await within(checkpoint).findByText(/The run has ended/)).toBeTruthy();
    expect(api.checkIn).toHaveBeenCalledWith("r1", null);
  });

  it("stores a typed decision", async () => {
    const api = fakeApi({ checkpoint: null, followups: [], unit_prices: [], ranges: [] });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const checkpoint = await screen.findByRole("region", { name: "Human checkpoint" });
    const save = within(checkpoint).getByRole("button", { name: "Save my decision" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    fireEvent.change(within(checkpoint).getByLabelText("Your decision (optional)"), {
      target: { value: "Per resolved ticket" },
    });
    fireEvent.click(save);

    expect(await within(checkpoint).findByText("Per resolved ticket")).toBeTruthy();
    expect(api.checkIn).toHaveBeenCalledWith("r1", "Per resolved ticket");
  });

  it("shows a stored checkpoint when the run is opened again", async () => {
    const api = fakeApi({
      checkpoint: { decision: null, reviewed_at: "2026-11-22T10:00:00Z" },
      followups: [],
      unit_prices: [],
      ranges: [],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    expect(await screen.findByText(/without recording a decision/)).toBeTruthy();
  });

  it("answers a follow-up with its citations", async () => {
    const api = fakeApi({ checkpoint: null, followups: [], unit_prices: [], ranges: [] });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const box = await screen.findByRole("region", { name: "Follow-up questions" });
    fireEvent.change(within(box).getByLabelText("Ask about the evidence"), {
      target: { value: "How does Fernly charge?" },
    });
    fireEvent.click(within(box).getByRole("button", { name: "Ask" }));

    expect(await within(box).findByText("Per seat on its Pro plan.")).toBeTruthy();
    expect(within(box).getByText("[1]")).toBeTruthy();
    expect(api.askFollowUp).toHaveBeenCalledWith("r1", "How does Fernly charge?");
  });

  it("offers to open the new run a follow-up started", async () => {
    const onOpenRun = vi.fn();
    const api = fakeApi({
      checkpoint: null,
      followups: [
        followUp({ kind: "new_run", answer: "Started a new run.", citations: [], new_run_id: "r2" }),
      ],
      unit_prices: [],
      ranges: [],
    });
    render(<RunReview runId="r1" onOpenRun={onOpenRun} api={api} />);

    fireEvent.click(await screen.findByRole("button", { name: "Open the new run" }));
    expect(onOpenRun).toHaveBeenCalledWith("r2");
  });
});

describe("unit prices on the review", () => {
  afterEach(cleanup);

  it("shows each unit price with its working and citations, grouped by pricing unit", async () => {
    const api = fakeApi({
      checkpoint: null,
      followups: [],
      unit_prices: [
        {
          unit: "conversation",
          prices: [
            unitPrice({}),
            unitPrice({ plan: "Team", low: "0.04", high: "0.06", working: "two prices", citations: [3] }),
            unitPrice({ plan: "Free", low: null, high: null, working: null, unknown: "annual price only" }),
          ],
        },
      ],
      ranges: [],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const table = await screen.findByRole("region", { name: "Unit prices" });
    expect(within(table).getByText("Per conversation")).toBeTruthy();
    expect(within(table).getByText("$0.049")).toBeTruthy();
    expect(within(table).getByText(/÷ 1000 conversation/)).toBeTruthy();
    expect(within(table).getAllByText("[2]").length).toBeGreaterThan(0);
    expect(within(table).getByText("$0.04 to $0.06")).toBeTruthy();
    expect(within(table).getByText("Unknown")).toBeTruthy();
    expect(within(table).getByText("annual price only")).toBeTruthy();
  });
});

describe("market price range on the review", () => {
  afterEach(cleanup);

  it("shows each range next to its group, with how many competitors it covers and the unknown ones", async () => {
    const api = fakeApi({
      checkpoint: null,
      followups: [],
      unit_prices: [{ unit: "seat", prices: [unitPrice({ low: "29", high: "29" })] }],
      ranges: [
        {
          unit: "seat",
          currency: "$",
          low: "29",
          high: "49",
          known: 2,
          total: 3,
          unknown: [{ company: "Gorgias", plan: "Pro", reason: "contact sales: no price on the page" }],
        },
      ],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const range = await screen.findByRole("region", { name: "Market price range per seat" });
    expect(within(range).getByText("$29 to $49")).toBeTruthy();
    expect(within(range).getByText(/known for 2 of 3/)).toBeTruthy();
    expect(within(range).getByText(/contact sales/)).toBeTruthy();
    expect(within(range).queryByText(/recommend|should|suggest/i)).toBeNull();
  });
});
