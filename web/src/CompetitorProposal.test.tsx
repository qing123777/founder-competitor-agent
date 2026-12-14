import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Proposal } from "./api";
import { CompetitorProposal } from "./CompetitorProposal";

const proposal: Proposal = {
  product_tags: [
    { kind: "does", value: "customer support" },
    { kind: "customer", value: "small businesses" },
  ],
  note: null,
  competitors: [
    {
      name: "Tidio",
      origin: "web search",
      website: "https://www.tidio.com/",
      pricing_url: "https://www.tidio.com/pricing/",
      what_it_does: "AI customer service chatbot software",
      tags: [],
      overlap: [
        { kind: "does", value: "customer support" },
        { kind: "customer", value: "small businesses" },
      ],
    },
    {
      name: "Replydesk",
      origin: "web search",
      website: "",
      pricing_url: "https://replydesk.example/pricing",
      what_it_does: "",
      tags: [],
      overlap: [{ kind: "does", value: "customer support" }],
    },
  ],
};

function setup(p: Proposal = proposal) {
  const onConfirm = vi.fn(async () => {});
  const onSearchExpand = vi.fn(async () => p);
  render(<CompetitorProposal proposal={p} onConfirm={onConfirm} onSearchExpand={onSearchExpand} />);
  return { onConfirm, onSearchExpand, region: screen.getByRole("region", { name: "Competitor proposal" }) };
}

const add = (region: HTMLElement, name: string, url: string) => {
  fireEvent.change(within(region).getByLabelText("Competitor name"), { target: { value: name } });
  fireEvent.change(within(region).getByLabelText("Pricing page"), { target: { value: url } });
};

describe("CompetitorProposal", () => {
  afterEach(cleanup);

  it("shows each proposal with why it was picked and confirms the list in one click", () => {
    const { onConfirm, region } = setup();

    const tidio = within(region).getByRole("listitem", { name: "Tidio" });
    expect(within(tidio).getByText(/model's reading, not checked/)).toBeTruthy();
    expect(
      within(tidio).getByText(/what it does: customer support; customer type: small businesses/),
    ).toBeTruthy();
    const replydesk = within(region).getByRole("listitem", { name: "Replydesk" });
    expect(within(replydesk).getByText(/web search/)).toBeTruthy();
    // The tags each one shares with the product are marked, not by colour alone.
    expect(within(tidio).getAllByText("(shared with you)", { exact: false })).toHaveLength(2);
    expect(within(replydesk).getAllByText("(shared with you)", { exact: false })).toHaveLength(1);

    fireEvent.click(within(region).getByRole("button", { name: "Confirm competitors" }));
    expect(onConfirm).toHaveBeenCalledWith([
      { name: "Tidio", pricing_url: "https://www.tidio.com/pricing/" },
      { name: "Replydesk", pricing_url: "https://replydesk.example/pricing" },
    ]);
  });

  it("shows a candidate from an old run with another origin without an origin line", () => {
    const old = {
      ...proposal.competitors[0],
      origin: "knowledge base",
    } as unknown as Proposal["competitors"][0];
    const { region } = setup({ ...proposal, competitors: [old] });
    const tidio = within(region).getByRole("listitem", { name: "Tidio" });
    expect(within(tidio).queryByText(/web search/i)).toBeNull();
    expect(tidio.textContent).not.toMatch(/undefined|Added by you/);
  });

  it("lets the founder remove, add and replace competitors before confirming", () => {
    const { onConfirm, region } = setup();

    fireEvent.click(within(region).getByRole("button", { name: "Remove Replydesk" }));
    add(region, "Fernly", "https://fernly.example/pricing");
    fireEvent.click(within(region).getByRole("button", { name: "Add competitor" }));
    fireEvent.click(within(region).getByRole("button", { name: "Replace Tidio" }));
    add(region, "Helpwave", "https://helpwave.example/pricing");
    fireEvent.click(within(region).getByRole("button", { name: "Put Helpwave in place of Tidio" }));
    fireEvent.click(within(region).getByRole("button", { name: "Confirm competitors" }));

    expect(onConfirm).toHaveBeenCalledWith([
      { name: "Helpwave", pricing_url: "https://helpwave.example/pricing" },
      { name: "Fernly", pricing_url: "https://fernly.example/pricing" },
    ]);
  });

  it("reveals all stored alternatives at once and swaps one in without searching again", () => {
    const alternatives = ["Fernly", "Assistly", "Answerly", "Supportly", "Helpdeskly"].map((name) => ({
      ...proposal.competitors[0],
      name,
      pricing_url: `https://${name.toLowerCase()}.example/pricing`,
    }));
    const { onConfirm, region } = setup({
      ...proposal,
      competitors: [...proposal.competitors, { ...proposal.competitors[0], name: "Helpwave" }],
      alternatives,
    });

    expect(within(region).queryByRole("region", { name: "More candidates" })).toBeNull();
    fireEvent.click(within(region).getByRole("button", { name: "Reveal all 5 stored candidates" }));
    const more = within(region).getByRole("region", { name: "More candidates" });
    expect(within(more).getAllByRole("listitem")).toHaveLength(5);
    expect(within(more).getByText("Supportly")).toBeTruthy();
    expect(within(region).queryByRole("button", { name: /remaining candidates/ })).toBeNull();
    fireEvent.click(within(more).getByRole("button", { name: "Replace Tidio with Fernly" }));

    expect(within(region).getByRole("listitem", { name: "Fernly" })).toBeTruthy();
    expect(within(region).queryByRole("listitem", { name: "Tidio" })).toBeNull();
    expect(onConfirm).not.toHaveBeenCalled();

    fireEvent.click(within(region).getByRole("button", { name: "Confirm competitors" }));
    expect(onConfirm).toHaveBeenCalledWith([
      { name: "Fernly", pricing_url: "https://fernly.example/pricing" },
      { name: "Replydesk", pricing_url: "https://replydesk.example/pricing" },
      { name: "Helpwave", pricing_url: "https://www.tidio.com/pricing/" },
    ]);
  });

  it("searches for another candidate pool separately from revealing stored candidates", async () => {
    const found = ["New One", "New Two"].map((name) => ({
      ...proposal.competitors[0],
      name,
      origin: "web search" as const,
      website: `https://${name.toLowerCase().replace(" ", "-")}.example/`,
      pricing_url: `https://${name.toLowerCase().replace(" ", "-")}.example/pricing`,
    }));
    const onConfirm = vi.fn(async () => {});
    const onSearchExpand = vi.fn(async () => ({
      ...proposal,
      alternatives: found,
      search_expansion_status: "done" as const,
      search_expansion_added: 2,
    }));
    render(<CompetitorProposal proposal={proposal} onConfirm={onConfirm} onSearchExpand={onSearchExpand} />);
    const region = screen.getByRole("region", { name: "Competitor proposal" });

    fireEvent.click(within(region).getByRole("button", { name: "Search for 8–10 more candidates" }));

    expect(onSearchExpand).toHaveBeenCalledOnce();
    expect(await within(region).findByText("New One")).toBeTruthy();
    expect(within(region).getByText("New Two")).toBeTruthy();
    expect(within(region).queryByRole("button", { name: "Search for 8–10 more candidates" })).toBeNull();
  });

  it("for a product that is not an AI agent, says so and offers only a new run: no hunt, no confirm", () => {
    const { region } = setup({
      ...proposal,
      competitors: [],
      note: "This is outside what I cover: I compare the prices of AI agent products, and yours does not look like one. If an AI does the work in your product, say so in your description and start a new run.",
      outside_scope: true,
    });
    expect(within(region).getByText(/This is outside what I cover/)).toBeTruthy();
    expect(within(region).getByRole("link", { name: "Start a new run" }).getAttribute("href")).toBe("#/");
    expect(within(region).queryByRole("button", { name: "Confirm competitors" })).toBeNull();
    expect(within(region).queryByRole("form", { name: "Add a competitor" })).toBeNull();
    expect(within(region).queryByText(/No price search starts until you confirm/)).toBeNull();
  });

  it("asks for a web address and allows at most three competitors", () => {
    const { region } = setup({ ...proposal, competitors: [], note: "No competitors could be proposed." });
    expect(within(region).getByText("No competitors could be proposed.")).toBeTruthy();
    const confirmButton = within(region).getByRole("button", {
      name: "Confirm competitors",
    }) as HTMLButtonElement;
    expect(confirmButton.disabled).toBe(true);
    expect(within(region).getByRole("form", { name: "Add a competitor" })).toBeTruthy();

    add(region, "Fernly", "fernly.example");
    fireEvent.click(within(region).getByRole("button", { name: "Add competitor" }));
    expect(within(region).getByRole("alert").textContent).toMatch(/https:\/\//);

    for (const n of [1, 2, 3, 4]) {
      add(region, `C${n}`, `https://c${n}.example/pricing`);
      fireEvent.click(within(region).getByRole("button", { name: "Add competitor" }));
    }
    expect(within(region).getAllByRole("listitem")).toHaveLength(3);
    expect(
      (within(region).getByRole("button", { name: "Add competitor" }) as HTMLButtonElement).disabled,
    ).toBe(true);
    expect(within(region).getByText("3 is the most per run.")).toBeTruthy();
    expect(confirmButton.disabled).toBe(false);
  });

  it("places each dot inside its ring's band, not on a ring's edge", () => {
    const { region } = setup();
    // The map is 400 units wide with the centre at 200; rings end at 72 (3 shared), 124 (2) and 172 (1 or 0).
    const radius = (name: RegExp) => {
      const dot = within(region).getByRole("button", { name }) as HTMLButtonElement;
      const pct = (v: string) => (Number.parseFloat(v) / 100) * 400;
      const x = dot.style.left ? pct(dot.style.left) : 400 - pct(dot.style.right);
      const y = pct(dot.style.top);
      return Math.hypot(x - 200, y - 200);
    };
    const tidio = radius(/^Tidio, 2 of 3/);
    expect(tidio).toBeGreaterThan(72 + 10);
    expect(tidio).toBeLessThan(124 - 10);
    const replydesk = radius(/^Replydesk, 1 of 3/);
    expect(replydesk).toBeGreaterThan(124 + 10);
    expect(replydesk).toBeLessThan(172 - 10);
  });
});
