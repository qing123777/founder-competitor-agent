import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, type Proposal } from "./api";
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

  it("keeps blocked candidates visible with an apology, reason, and original link", () => {
    const blocked = {
      ...proposal.competitors[0],
      name: "Blockedly",
      pricing_url: "https://blockedly.example/pricing",
      access_state: "blocked" as const,
      access_reason: "The site's robots.txt asks agents not to read this page",
    };
    const { region } = setup({ ...proposal, blocked_candidates: [blocked] });

    const section = within(region).getByRole("heading", { name: "Links we could not check" }).parentElement
      ?.parentElement as HTMLElement;
    const link = within(section).getByRole("link", { name: "Blockedly" });
    expect(link.getAttribute("href")).toBe("https://blockedly.example/pricing");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(within(section).getByText(/Sorry, we could not check this link/).textContent).toContain(
      "robots.txt asks agents not to read this page",
    );
    expect(within(region).getByRole("list", { name: "Competitors" }).textContent).not.toContain("Blockedly");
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
    expect(within(region).getByRole("button", { name: "Tidio, 2 of 3 tags shared" })).toBeTruthy();
    fireEvent.click(within(tidio).getByRole("button", { name: "Replace Tidio" }));
    expect(within(tidio).getByRole("group", { name: "Replace Tidio" }).textContent).not.toMatch(/undefined/);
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

  it("opens Replace under its own row and swaps in a stored candidate with Use instead of", () => {
    const alternatives = ["Fernly", "Assistly"].map((name) => ({
      ...proposal.competitors[0],
      name,
      website: `https://${name.toLowerCase()}.example/`,
      pricing_url: `https://${name.toLowerCase()}.example/pricing`,
    }));
    const { onConfirm, onSearchExpand, region } = setup({
      ...proposal,
      competitors: [...proposal.competitors, { ...proposal.competitors[0], name: "Helpwave" }],
      alternatives,
    });

    const tidio = within(region).getByRole("listitem", { name: "Tidio" });
    const replace = within(tidio).getByRole("button", { name: "Replace Tidio" });
    expect(replace.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(replace);
    expect(replace.getAttribute("aria-expanded")).toBe("true");
    // The panel sits inside Tidio's own row, not at the end of the list.
    const panel = within(tidio).getByRole("group", { name: "Replace Tidio" });
    fireEvent.click(within(panel).getByRole("button", { name: "More candidates" }));
    expect(onSearchExpand).not.toHaveBeenCalled();
    fireEvent.click(within(panel).getByRole("button", { name: "Use instead of Tidio: Fernly" }));

    expect(within(region).getByRole("listitem", { name: "Fernly" })).toBeTruthy();
    expect(within(region).queryByRole("listitem", { name: "Tidio" })).toBeNull();
    expect(within(region).queryByRole("group", { name: /^Replace/ })).toBeNull();
    fireEvent.click(within(region).getByRole("button", { name: "Confirm competitors" }));
    expect(onConfirm).toHaveBeenCalledWith([
      { name: "Fernly", pricing_url: "https://fernly.example/pricing" },
      { name: "Replydesk", pricing_url: "https://replydesk.example/pricing" },
      { name: "Helpwave", pricing_url: "https://www.tidio.com/pricing/" },
    ]);
  });

  it("hides the add form while three are listed, and brings it back once there is room", () => {
    const { region } = setup({
      ...proposal,
      competitors: [...proposal.competitors, { ...proposal.competitors[0], name: "Helpwave" }],
      alternatives: [{ ...proposal.competitors[0], name: "Fernly", website: "https://fernly.example/" }],
    });
    expect(within(region).queryByRole("form", { name: "Add a competitor" })).toBeNull();
    expect(
      within(region).getByText("3 is the most per run, so a candidate you pick swaps in for one above."),
    ).toBeTruthy();

    fireEvent.click(within(region).getByRole("button", { name: "Remove Helpwave" }));
    expect(within(region).getByRole("form", { name: "Add a competitor" })).toBeTruthy();
    expect(within(region).queryByText(/is the most per run/)).toBeNull();
    fireEvent.click(within(region).getByRole("button", { name: "More candidates" }));
    fireEvent.click(within(region).getByRole("button", { name: "Add: Fernly" }));
    expect(within(region).getByRole("listitem", { name: "Fernly" })).toBeTruthy();
    expect(within(region).queryByRole("form", { name: "Add a competitor" })).toBeNull();
  });

  it("shows stored candidates first and searches the web only when none are left", async () => {
    const found = ["New One", "New Two"].map((name) => ({
      ...proposal.competitors[0],
      name,
      origin: "web search" as const,
      website: `https://${name.toLowerCase().replace(" ", "-")}.example/`,
      pricing_url: `https://${name.toLowerCase().replace(" ", "-")}.example/pricing`,
    }));
    const stored = { ...proposal.competitors[0], name: "Fernly", website: "https://fernly.example/" };
    const onSearchExpand = vi.fn(async () => ({ ...proposal, alternatives: [stored, ...found] }));
    render(
      <CompetitorProposal
        proposal={{ ...proposal, alternatives: [stored] }}
        onConfirm={vi.fn()}
        onSearchExpand={onSearchExpand}
      />,
    );
    const region = screen.getByRole("region", { name: "Competitor proposal" });
    // No promised number of candidates.
    expect(within(region).queryByText(/\d+ more candidates/)).toBeNull();

    fireEvent.click(within(region).getByRole("button", { name: "More candidates" }));
    expect(onSearchExpand).not.toHaveBeenCalled();
    expect(within(region).getByText("Fernly")).toBeTruthy();

    fireEvent.click(within(region).getByRole("button", { name: "More candidates" }));
    expect(onSearchExpand).toHaveBeenCalledOnce();
    expect(await within(region).findByText("New One")).toBeTruthy();
    expect(within(region).getByText("New Two")).toBeTruthy();
    expect(within(region).queryByRole("button", { name: "More candidates" })).toBeNull();
  });

  it("says when another search found nothing new", async () => {
    const { onSearchExpand, region } = setup();
    fireEvent.click(within(region).getByRole("button", { name: "More candidates" }));
    expect(onSearchExpand).toHaveBeenCalledOnce();
    expect(await within(region).findByText("No more candidates found.")).toBeTruthy();
    expect(within(region).queryByRole("button", { name: "More candidates" })).toBeNull();
  });

  it("shows a failed confirm under the Confirm button in plain words, keeping the list", async () => {
    const onConfirm = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    render(<CompetitorProposal proposal={proposal} onConfirm={onConfirm} onSearchExpand={vi.fn()} />);
    const confirm = screen.getByRole("button", { name: "Confirm competitors" });
    fireEvent.click(confirm);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(
      "Could not confirm the competitors: the server did not answer. Your list is kept, so you can try again.",
    );
    expect(confirm.getAttribute("aria-describedby")).toBe(alert.id);
    expect(screen.getByRole("listitem", { name: "Tidio" })).toBeTruthy();
  });

  it("shows the server's own words when it refuses, and a failed search under its button", async () => {
    const onConfirm = vi.fn(async () => {
      throw new ApiError("The run is not waiting for its competitors.", 409, true);
    });
    const onSearchExpand = vi.fn(async (): Promise<Proposal> => {
      throw new ApiError("Could not search for more competitors (502).", 502);
    });
    render(<CompetitorProposal proposal={proposal} onConfirm={onConfirm} onSearchExpand={onSearchExpand} />);
    fireEvent.click(screen.getByRole("button", { name: "Confirm competitors" }));
    expect((await screen.findByRole("alert")).textContent).toBe(
      "The run is not waiting for its competitors.",
    );

    const more = screen.getByRole("button", { name: "More candidates" });
    fireEvent.click(more);
    await waitFor(() => expect(screen.getAllByRole("alert")).toHaveLength(2));
    const searchError = screen.getByText(/Could not search for more candidates/);
    expect(searchError.textContent).toBe(
      "Could not search for more candidates: the server did not answer. Try again.",
    );
    // Right under the button that failed, which stays for a retry.
    expect(more.parentElement?.contains(searchError)).toBe(true);
    expect((screen.getByRole("button", { name: "More candidates" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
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
    expect(within(region).queryByText(/Nothing gets priced until you confirm/)).toBeNull();
  });

  it("asks for a web address and allows at most three competitors", () => {
    const { region } = setup({
      ...proposal,
      competitors: [],
      note: "We couldn't find any close competitors.",
    });
    expect(within(region).getByText("We couldn't find any close competitors.")).toBeTruthy();
    const confirmButton = within(region).getByRole("button", {
      name: "Confirm competitors",
    }) as HTMLButtonElement;
    expect(confirmButton.disabled).toBe(true);
    expect(within(region).getByRole("form", { name: "Add a competitor" })).toBeTruthy();

    add(region, "Fernly", "fernly.example");
    fireEvent.click(within(region).getByRole("button", { name: "Add competitor" }));
    expect(within(region).getByRole("alert").textContent).toMatch(/https:\/\//);

    for (const n of [1, 2, 3]) {
      add(region, `C${n}`, `https://c${n}.example/pricing`);
      fireEvent.click(within(region).getByRole("button", { name: "Add competitor" }));
    }
    expect(within(region).getAllByRole("listitem")).toHaveLength(3);
    expect(within(region).queryByRole("form", { name: "Add a competitor" })).toBeNull();
    expect(within(region).getByText(/3 is the most per run/)).toBeTruthy();
    expect(confirmButton.disabled).toBe(false);
  });

  it("draws proposed competitors as solid dots and only the founder's own as dashed, with no legend", () => {
    const { region } = setup();
    add(region, "Fernly", "https://fernly.example/pricing");
    fireEvent.click(within(region).getByRole("button", { name: "Add competitor" }));
    const dot = (name: RegExp) =>
      (within(region).getByRole("button", { name }).firstElementChild as HTMLElement).className;
    expect(dot(/^Tidio, 2 of 3/)).toMatch(/border-solid/);
    expect(dot(/^Fernly, 0 of 3 tags shared, added by you/)).toMatch(/border-dashed/);
    expect(within(region).queryByText(/Web search or added by you/)).toBeNull();
    expect(within(region).queryByText("Web search, tags unchecked")).toBeNull();
    // One sentence says the tags are a guess to check.
    expect(
      within(region).getByText(/The tags\s+are our best guess, so give them a quick check\./),
    ).toBeTruthy();
  });

  it("shows the product's tags once above the table, with what the tick means", () => {
    const { region } = setup();
    expect(within(region).getByText("Your product:")).toBeTruthy();
    expect(within(region).getByText("customer support", { selector: "span.bg-brand-soft" })).toBeTruthy();
    expect(within(region).getByText("= same as yours")).toBeTruthy();
    expect(within(region).queryByText(/^You:/)).toBeNull();
  });

  it("shows a bold dash for a tag that is not known, read out as not known", () => {
    const { region } = setup();
    const tidio = within(region).getByRole("listitem", { name: "Tidio" });
    // Tidio has no "pricing" tag.
    const dash = within(tidio).getByText("–");
    expect(dash.className).toContain("font-bold");
    expect(dash.getAttribute("aria-hidden")).toBe("true");
    expect(within(tidio).getByText("not known").className).toContain("sr-only");
  });

  it("keeps More candidates below a full list, where a candidate swaps in for the one you pick", () => {
    const { onConfirm, region } = setup({
      ...proposal,
      competitors: [...proposal.competitors, { ...proposal.competitors[0], name: "Helpwave" }],
      alternatives: [{ ...proposal.competitors[0], name: "Fernly", website: "https://fernly.example/" }],
    });
    fireEvent.click(within(region).getByRole("button", { name: "More candidates" }));
    fireEvent.click(within(region).getByRole("button", { name: "Swap in: Fernly" }));
    const choose = within(region).getByRole("group", { name: "Swap in Fernly instead of" });
    fireEvent.click(within(choose).getByRole("button", { name: "Cancel" }));
    expect(within(region).queryByRole("group", { name: /^Swap in/ })).toBeNull();

    fireEvent.click(within(region).getByRole("button", { name: "Swap in: Fernly" }));
    fireEvent.click(within(region).getByRole("button", { name: "Replydesk" }));
    expect(within(region).queryByRole("listitem", { name: "Replydesk" })).toBeNull();
    fireEvent.click(within(region).getByRole("button", { name: "Confirm competitors" }));
    expect(onConfirm).toHaveBeenCalledWith([
      { name: "Tidio", pricing_url: "https://www.tidio.com/pricing/" },
      { name: "Fernly", pricing_url: "https://www.tidio.com/pricing/" },
      { name: "Helpwave", pricing_url: "https://www.tidio.com/pricing/" },
    ]);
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
