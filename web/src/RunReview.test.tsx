import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Claim, FollowUp, Review, ReviewCard, UnitPrice } from "./api";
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

type Start = Omit<Review, "cards" | "currency" | "currencies"> & Partial<Review>;

function fakeApi(start: Start, reply = followUp({})): ReviewApi {
  let review: Review = { cards: [], currency: null, currencies: [], ...start };
  return {
    getReview: vi.fn(async (_id: string, _currency?: string | null) => review),
    answerCard: vi.fn(async (_id: string, cardId: string, sourceId: number | null) => {
      review = {
        ...review,
        cards: review.cards.map((c) => (c.id === cardId ? { ...c, answer: sourceId } : c)),
      };
      return review.cards.find((c) => c.id === cardId) as ReviewCard;
    }),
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

  it("signs off with the typed decision in one click, so the text is never thrown away", async () => {
    const api = fakeApi({ checkpoint: null, followups: [], unit_prices: [], ranges: [] });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const checkpoint = await screen.findByRole("region", { name: "Human checkpoint" });
    // One sign-off action: no second button that could save without the decision.
    expect(
      within(checkpoint)
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["Go to it", "I've reviewed this"]);
    fireEvent.change(within(checkpoint).getByLabelText("Your decision (optional)"), {
      target: { value: "Per resolved ticket" },
    });
    fireEvent.click(within(checkpoint).getByRole("button", { name: "I've reviewed this" }));

    expect(await within(checkpoint).findByText("Per resolved ticket")).toBeTruthy();
    expect(api.checkIn).toHaveBeenCalledWith("r1", "Per resolved ticket");
  });

  it("changes a stored decision and signs off again with the new text", async () => {
    const api = fakeApi({
      checkpoint: { decision: "Per seat", reviewed_at: "2026-11-22T10:00:00Z" },
      followups: [],
      unit_prices: [],
      ranges: [],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    fireEvent.click(await screen.findByRole("button", { name: "Change my decision" }));
    const checkpoint = screen.getByRole("region", { name: "Human checkpoint" });
    const box = within(checkpoint).getByLabelText("Your decision (optional)") as HTMLTextAreaElement;
    expect(box.value).toBe("Per seat");
    fireEvent.change(box, { target: { value: "Per resolved ticket" } });
    fireEvent.click(within(checkpoint).getByRole("button", { name: "I've reviewed this" }));

    expect(await screen.findByText("Per resolved ticket")).toBeTruthy();
    expect(api.checkIn).toHaveBeenLastCalledWith("r1", "Per resolved ticket");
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

    // No claims are loaded here, so the citation stays a plain number after the answer.
    expect(await within(box).findByText("Per seat on its Pro plan. [1]")).toBeTruthy();
    // Asked in the currency on screen, so a reply may quote the unit price the founder is reading (#38).
    expect(api.askFollowUp).toHaveBeenCalledWith("r1", "How does Fernly charge?", "USD");
  });

  it("shows the answer being written and checked, then types the checked answer out word by word (#42)", async () => {
    let send: (f: FollowUp) => void = () => {};
    const api = fakeApi({ checkpoint: null, followups: [], unit_prices: [], ranges: [] });
    api.askFollowUp = vi.fn(
      () =>
        new Promise<FollowUp>((resolve) => {
          send = resolve;
        }),
    );
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const box = await screen.findByRole("region", { name: "Follow-up questions" });
    fireEvent.change(within(box).getByLabelText("Ask about the evidence"), {
      target: { value: "How does Fernly charge?" },
    });
    fireEvent.click(within(box).getByRole("button", { name: "Ask" }));

    // Where the answer will go: the question, and the answer being written and checked.
    const list = await within(box).findByRole("list");
    expect(within(list).getByText("How does Fernly charge?")).toBeTruthy();
    expect(within(list).getByText("Writing and checking the answer…")).toBeTruthy();
    expect(within(box).getByRole("status").textContent).toBe("Writing and checking the answer…");

    const answer = "Fernly charges per seat on its Pro plan, billed each month, with no free tier at all.";
    send(followUp({ answer, citations: [] }));
    // Typed out: drawn once, its words shown one after another, hidden from screen readers, which get the
    // whole answer once.
    await waitFor(() => expect(box.querySelectorAll("[data-w][data-on]").length).toBeGreaterThan(1));
    const words = box.querySelectorAll("[data-w]");
    expect(words.length).toBe(answer.split(" ").length);
    expect(box.querySelectorAll("[data-w]:not([data-on])").length).toBeGreaterThan(0);
    expect(words[0].closest("[aria-hidden='true']")).not.toBeNull();
    expect(within(box).queryByText(answer)).toBeNull();
    expect(within(box).getByRole("status").textContent).toBe(`Answer: ${answer}`);
    expect(within(box).queryByText("Checked: no price advice")).toBeNull();

    expect(await within(box).findByText(answer)).toBeTruthy();
    expect(within(box).getByText(answer).closest("[aria-hidden='true']")).toBeNull();
    expect(within(box).getByText("Checked: no price advice")).toBeTruthy();
  });

  it("tells screen readers the answer's words, without markdown's marks", async () => {
    const api = fakeApi(
      { checkpoint: null, followups: [], unit_prices: [], ranges: [] },
      followUp({
        answer: "**Fernly** charges per seat [1].\n\n| Plan | Price |\n|---|---|\n| Pro | $49 |",
        citations: [],
      }),
    );
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const box = await screen.findByRole("region", { name: "Follow-up questions" });
    fireEvent.change(within(box).getByLabelText("Ask about the evidence"), {
      target: { value: "How does Fernly charge?" },
    });
    fireEvent.click(within(box).getByRole("button", { name: "Ask" }));

    await waitFor(() =>
      expect(within(box).getByRole("status").textContent).toBe(
        "Answer: Fernly charges per seat [1]. Plan, Price Pro, $49",
      ),
    );
  });

  it("types the no-price pointer without the checked tag", async () => {
    const pointer = "I don't suggest a price for your product.";
    const api = fakeApi(
      { checkpoint: null, followups: [], unit_prices: [], ranges: [] },
      followUp({ kind: "no_price", answer: pointer, citations: [] }),
    );
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const box = await screen.findByRole("region", { name: "Follow-up questions" });
    fireEvent.change(within(box).getByLabelText("Ask about the evidence"), {
      target: { value: "What should I charge?" },
    });
    fireEvent.click(within(box).getByRole("button", { name: "Ask" }));

    expect(await within(box).findByText(pointer)).toBeTruthy();
    expect(within(box).queryByText("Checked: no price advice")).toBeNull();
  });

  it("shows answers loaded with the run at once, the checked ones tagged", async () => {
    const api = fakeApi({
      checkpoint: null,
      followups: [
        followUp({ answer: "Per seat, billed each month, on every one of its plans.", citations: [] }),
      ],
      unit_prices: [],
      ranges: [],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const box = await screen.findByRole("region", { name: "Follow-up questions" });
    const text = within(box).getByText("Per seat, billed each month, on every one of its plans.");
    expect(text.closest("[aria-hidden='true']")).toBeNull();
    expect(within(box).getByText("Checked: no price advice")).toBeTruthy();
  });

  it("shows a new answer at once when the founder prefers reduced motion", async () => {
    const matchMedia = vi.fn((query: string) => ({ matches: query.includes("reduce") }));
    vi.stubGlobal("matchMedia", matchMedia);
    try {
      const answer = "Per seat, billed each month, on every one of its plans and add-ons.";
      const api = fakeApi(
        { checkpoint: null, followups: [], unit_prices: [], ranges: [] },
        followUp({ answer, citations: [] }),
      );
      render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

      const box = await screen.findByRole("region", { name: "Follow-up questions" });
      fireEvent.change(within(box).getByLabelText("Ask about the evidence"), {
        target: { value: "How does Fernly charge?" },
      });
      fireEvent.click(within(box).getByRole("button", { name: "Ask" }));

      await waitFor(() => expect(within(box).queryByText("Writing and checking the answer…")).toBeNull());
      // Whole as soon as it arrives: no typing.
      const text = within(box).getByText(answer);
      expect(text.closest("[aria-hidden='true']")).toBeNull();
      expect(within(box).getByText("Checked: no price advice")).toBeTruthy();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("renders an answer as markdown, with a copyable table and citations that open their source", async () => {
    const claim: Claim = {
      id: "c1",
      company: "Fernly",
      plan: "Pro",
      kind: "price",
      value_text: "$49 per seat / month",
      quote: "$49 per seat / month",
      label: "verified",
      reason: null,
      citation: 1,
      support_check: null,
      source: {
        id: 7,
        url: "https://fernly.example/pricing",
        source_type: "official",
        access_state: "readable",
        read_at: "2026-11-22T09:30:00+00:00",
        has_saved_page: true,
      },
    };
    const api = fakeApi({
      checkpoint: null,
      followups: [
        followUp({
          answer:
            "**Fernly** charges per seat [1].\n\n| Plan | Price |\n|---|---|\n| Pro | $49 |\n\n<b>raw</b>",
          citations: [1, 2],
        }),
      ],
      unit_prices: [],
      ranges: [],
    });
    render(
      <RunReview
        runId="r1"
        onOpenRun={() => {}}
        api={api}
        claims={[claim]}
        loadSavedPage={async () => "Pro: $49 per seat / month"}
      />,
    );

    const box = await screen.findByRole("region", { name: "Follow-up questions" });
    expect(within(box).getByText("Fernly").tagName).toBe("STRONG");
    const table = within(box).getByRole("table");
    expect(within(table).getByRole("columnheader", { name: "Price" })).toBeTruthy();
    expect(within(table).getByRole("cell", { name: "$49" })).toBeTruthy();
    // Raw HTML is never rendered as HTML.
    expect(box.querySelector("b")).toBeNull();
    // [2] has no claim in this run, so it is a plain number; [1] opens the citation side panel.
    expect(within(box).queryByRole("button", { name: "Citation 2" })).toBeNull();
    fireEvent.click(within(box).getByRole("button", { name: "Citation 1" }));
    expect(await screen.findByRole("dialog", { name: "Citation 1" })).toBeTruthy();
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

  it("puts the range and unit prices first, then the evidence, and the checkpoint after the review cards", async () => {
    const api = fakeApi({
      checkpoint: null,
      followups: [],
      unit_prices: [{ unit: "seat", prices: [unitPrice({ low: "29", high: "29" })] }],
      ranges: [],
      cards: [card()],
    });
    render(
      <RunReview
        runId="r1"
        onOpenRun={() => {}}
        api={api}
        evidence={<section aria-label="Evidence matrix">matrix</section>}
      />,
    );

    const prices = await screen.findByRole("region", { name: "Unit prices" });
    const matrix = screen.getByRole("region", { name: "Evidence matrix" });
    const cards = screen.getByText("1 value needs your judgment");
    const checkpoint = screen.getByRole("region", { name: "Human checkpoint" });
    const comesFirst = (a: Element, b: Element) =>
      Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    expect(comesFirst(prices, matrix)).toBe(true);
    expect(comesFirst(matrix, cards)).toBe(true);
    // In page order (a phone's order), nobody is asked to sign off before seeing the evidence.
    expect(comesFirst(cards, checkpoint)).toBe(true);
  });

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

const card = (over: Partial<ReviewCard> = {}): ReviewCard => ({
  id: "c1",
  company: "Fernly",
  plan: "Pro",
  kind: "price",
  inclusion: null,
  unit: "seat",
  sides: [
    {
      source_id: 11,
      claim_ids: ["c1"],
      value_text: "$59 per seat / month",
      quote: "Pro: $59 per seat / month",
      url: "https://fernly.example/pricing",
      page_date: null,
      citation: 1,
    },
    {
      source_id: 12,
      claim_ids: ["c2"],
      value_text: "$49 per seat / month",
      quote: "The Pro plan is $49 per seat / month.",
      url: "https://fernly.example/faq",
      page_date: "2026-11-02",
      citation: 2,
    },
  ],
  answer: null,
  ...over,
});

describe("review cards", () => {
  afterEach(cleanup);

  it("shows every card at once with both sources, each starting as leave in doubt", async () => {
    const api = fakeApi({
      checkpoint: null,
      followups: [],
      unit_prices: [],
      ranges: [],
      cards: [card(), card({ id: "c3", plan: "Team" })],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    expect(await screen.findByText("2 values need your judgment")).toBeTruthy();
    const first = screen.getByRole("listitem", { name: /Review card: Fernly, Pro plan/ });
    expect(within(first).getByText("$59 per seat / month")).toBeTruthy();
    expect(within(first).getByText("“The Pro plan is $49 per seat / month.”")).toBeTruthy();
    expect(within(first).getByText(/fernly\.example\/faq · 2026-11-02/)).toBeTruthy();
    const doubt = within(first).getByRole("radio", { name: /Leave in doubt/ }) as HTMLInputElement;
    expect(doubt.checked).toBe(true);
    // The sign-off does not wait on the cards.
    const checkpoint = screen.getByRole("region", { name: "Human checkpoint" });
    expect(
      (within(checkpoint).getByRole("button", { name: "I've reviewed this" }) as HTMLButtonElement).disabled,
    ).toBe(false);
  });

  it("saves a pick, then tells the run page so the matrix shows it", async () => {
    const onCardAnswered = vi.fn();
    const api = fakeApi({ checkpoint: null, followups: [], unit_prices: [], ranges: [], cards: [card()] });
    render(<RunReview runId="r1" onOpenRun={() => {}} onCardAnswered={onCardAnswered} api={api} />);

    const faq = await screen.findByRole("radio", { name: /\$49 per seat/ });
    fireEvent.click(faq);

    await vi.waitFor(() => expect(onCardAnswered).toHaveBeenCalled());
    expect(api.answerCard).toHaveBeenCalledWith("r1", "c1", 12);
    expect(((await screen.findByRole("radio", { name: /\$49 per seat/ })) as HTMLInputElement).checked).toBe(
      true,
    );
  });

  it("keeps the answers once the founder has signed off", async () => {
    const api = fakeApi({
      checkpoint: { decision: null, reviewed_at: "2026-11-22T10:00:00Z" },
      followups: [],
      unit_prices: [],
      ranges: [],
      cards: [card({ answer: 11 })],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const picked = (await screen.findByRole("radio", { name: /\$59 per seat/ })) as HTMLInputElement;
    expect(picked.checked).toBe(true);
    expect(picked.disabled).toBe(true);
    expect(screen.getByText(/answers are kept/)).toBeTruthy();
  });
});

describe("unit prices in another currency", () => {
  afterEach(cleanup);

  it("reads the review again in the picked currency and shows the rate, its day and its source", async () => {
    const asShown: Review = {
      checkpoint: null,
      followups: [],
      cards: [],
      unit_prices: [{ unit: "conversation", prices: [unitPrice({})] }],
      ranges: [],
      currency: null,
      currencies: ["MYR", "USD"],
    };
    const inMyr: Review = {
      ...asShown,
      unit_prices: [
        {
          unit: "conversation",
          prices: [
            unitPrice({
              currency: "MYR",
              low: "0.2156",
              high: "0.2156",
              original: { currency: "$", low: "0.049", high: "0.049" },
            }),
          ],
        },
      ],
      currency: {
        code: "MYR",
        date: "2026-11-27",
        source: "Frankfurter (European Central Bank reference rates)",
        rates: { USD: "4.4" },
        note: null,
      },
    };
    const api = fakeApi(asShown);
    api.getReview = vi.fn(async (_id: string, currency?: string | null) =>
      currency === "MYR" ? inMyr : asShown,
    );
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const table = await screen.findByRole("region", { name: "Unit prices" });
    expect(within(table).getByText("$0.049")).toBeTruthy();
    expect(within(table).getByText("Prices as shown on the pages.")).toBeTruthy();
    fireEvent.change(within(table).getByLabelText("Show prices in"), { target: { value: "MYR" } });

    expect(await within(table).findByText("0.2156 MYR")).toBeTruthy();
    expect(api.getReview).toHaveBeenLastCalledWith("r1", "MYR");
    // The rate line under the dropdown, with the day and the rate as data.
    const rateLine = within(table).getByText(
      (_, el) => el?.tagName === "P" && (el.textContent ?? "").startsWith("Converted from USD"),
    );
    expect(rateLine.textContent).toMatch(/Rates from Frankfurter .*, 2026-11-27: 1 USD = 4\.4 MYR\./);
  });

  it("opens with unit prices in US dollars, and the founder can still pick them as on the pages", async () => {
    const api = fakeApi({
      checkpoint: null,
      followups: [],
      unit_prices: [{ unit: "conversation", prices: [unitPrice({})] }],
      ranges: [],
      currencies: ["MYR", "USD"],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const table = await screen.findByRole("region", { name: "Unit prices" });
    expect(api.getReview).toHaveBeenCalledWith("r1", "USD");
    expect(api.getReview).not.toHaveBeenCalledWith("r1", null);
    fireEvent.change(within(table).getByLabelText("Show prices in"), { target: { value: "" } });
    await waitFor(() => expect(api.getReview).toHaveBeenLastCalledWith("r1", null));
  });

  it("says why figures stayed in their own currency when the rate service failed", async () => {
    const api = fakeApi({
      checkpoint: null,
      followups: [],
      unit_prices: [{ unit: "conversation", prices: [unitPrice({})] }],
      ranges: [],
      currency: {
        code: "MYR",
        date: null,
        source: "Frankfurter",
        rates: {},
        note: "Exchange rates could not be fetched, so prices stay in the currency the pages show.",
      },
      currencies: ["MYR"],
    });
    render(<RunReview runId="r1" onOpenRun={() => {}} api={api} />);

    const table = await screen.findByRole("region", { name: "Unit prices" });
    // A warning, in red, right where the founder picked the currency.
    const warning = within(table).getByRole("alert");
    expect(warning.textContent).toMatch(/Exchange rates could not be fetched/);
    expect(warning.className).toContain("text-destructive");
    expect(within(table).getByText("$0.049")).toBeTruthy();
  });
});
