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
      kb_id: "tidio",
      name: "Tidio",
      origin: "knowledge base",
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
      kb_id: null,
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
  render(<CompetitorProposal proposal={p} onConfirm={onConfirm} />);
  return { onConfirm, region: screen.getByRole("region", { name: "Competitor proposal" }) };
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
    expect(within(tidio).getByText(/company directory/)).toBeTruthy();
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

  it("asks for a web address and allows at most three competitors", () => {
    const { region } = setup({ ...proposal, competitors: [], note: "No competitors could be proposed." });
    expect(within(region).getByText("No competitors could be proposed.")).toBeTruthy();
    const confirmButton = within(region).getByRole("button", {
      name: "Confirm competitors",
    }) as HTMLButtonElement;
    expect(confirmButton.disabled).toBe(true);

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
});
