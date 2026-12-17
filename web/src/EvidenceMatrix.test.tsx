import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Claim } from "./api";
import { EvidenceMatrix } from "./EvidenceMatrix";

const claim = (over: Partial<Claim>): Claim => ({
  id: "c1",
  company: "Fernly",
  plan: "Pro",
  kind: "price",
  value_text: "$49 per seat / month",
  quote: "$49 per seat / month, billed monthly",
  label: "verified",
  reason: "Official pricing page",
  citation: 1,
  support_check: { quote_found: true, numbers_match: true, nli_score: 0.97 },
  source: {
    id: 7,
    url: "https://fernly.example/pricing",
    source_type: "official",
    access_state: "readable",
    read_at: "2026-11-22T09:30:00+00:00",
    has_saved_page: true,
  },
  ...over,
});

describe("EvidenceMatrix", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("shows one column per competitor and the claim's value, label and citation in its cell", () => {
    render(<EvidenceMatrix runId="r1" claims={[claim({})]} />);
    const cell = screen.getByRole("cell", { name: /\$49 per seat/ });
    expect(screen.getByRole("columnheader", { name: "Fernly" })).toBeTruthy();
    expect(within(cell).getByText("verified")).toBeTruthy();
    expect(within(cell).getByRole("button", { name: "Citation 1" })).toBeTruthy();
  });

  it("explains each of the five labels in one plain line next to the matrix", () => {
    const { container } = render(<EvidenceMatrix runId="r1" claims={[claim({})]} />);
    const legend = container.querySelector('dl[aria-label="What the labels mean"]');
    expect(legend).toBeTruthy();
    const terms = within(legend as HTMLElement)
      .getAllByRole("term")
      .map((t) => t.textContent);
    expect(terms).toEqual(["verified", "company-claimed", "outdated", "conflicting", "unknown"]);
    expect(within(legend as HTMLElement).getByText(/a newer source replaces it/)).toBeTruthy();
    expect(within(legend as HTMLElement).getByText(/open the label to see why/)).toBeTruthy();
  });

  it("keeps an unknown label's reason behind the label, and the label shows it inline", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[claim({ label: "unknown", reason: "Quote not found on the page" })]}
      />,
    );
    expect(screen.queryByText("Quote not found on the page")).toBeNull();
    const why = screen.getByRole("button", { name: "unknown, show details" });
    expect(why.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(why);
    expect(why.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("Quote not found on the page")).toBeTruthy();
    fireEvent.click(why);
    expect(screen.queryByText("Quote not found on the page")).toBeNull();
  });

  it("shows a verified label with nothing behind it as a plain tag, not a button", () => {
    render(<EvidenceMatrix runId="r1" claims={[claim({})]} />);
    expect(screen.queryByRole("button", { name: /show details/ })).toBeNull();
  });

  it("opens the citation side panel with the highlighted quote, and closing it returns to the matrix", async () => {
    const fetchMock = vi.fn(async () => Response.json({ text: "Pro\n$49 per seat / month, billed monthly" }));
    vi.stubGlobal("fetch", fetchMock);
    render(<EvidenceMatrix runId="r1" claims={[claim({})]} />);
    expect(screen.queryByRole("dialog")).toBeNull();

    const cite = screen.getByRole("button", { name: "Citation 1" });
    fireEvent.click(cite);
    const panel = screen.getByRole("dialog", { name: "Citation 1" });
    expect(
      await within(panel).findByText("$49 per seat / month, billed monthly", { selector: "mark" }),
    ).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith("/api/runs/r1/sources/7/page");

    fireEvent.click(within(panel).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(cite);
    vi.unstubAllGlobals();
  });

  it("shows only the newer value, with the outdated one and its reason behind the newer value's label", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Response.json({ text: "Pro: $49 per seat / month" })),
    );
    const reason =
      "Replaced by a newer official page: $59 per seat / month (fernly.example/pricing, 2026-10-01)";
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[
          claim({
            id: "c1",
            value_text: "$49 per seat / month",
            label: "outdated",
            reason,
            replaced_by: "c2",
          }),
          claim({
            id: "c2",
            value_text: "$59 per seat / month",
            citation: 2,
            quote: "Pro: $59 per seat / month",
          }),
        ]}
      />,
    );
    const cell = screen.getByRole("cell", { name: /\$59 per seat/ });
    const values = () => within(cell).getAllByText(/per seat \/ month$/, { selector: ".value" });
    expect(values().map((v) => v.textContent)).toEqual(["$59 per seat / month"]);
    expect(within(cell).queryByText(reason)).toBeNull();

    fireEvent.click(within(cell).getByRole("button", { name: "verified, show details" }));
    expect(values().map((v) => v.textContent)).toEqual(["$59 per seat / month", "$49 per seat / month"]);
    expect(within(cell).getByText(reason)).toBeTruthy();
    expect(within(cell).getByText("outdated")).toBeTruthy();

    fireEvent.click(within(cell).getByRole("button", { name: "Citation 1" }));
    expect(screen.getByRole("dialog", { name: "Citation 1" })).toBeTruthy();
  });

  it("links an outdated value whose newer claim sits elsewhere to it, behind its label", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[
          claim({ id: "c1", label: "outdated", reason: "Old", replaced_by: "c2" }),
          claim({ id: "c2", citation: 2, company: "Tallowbot" }),
        ]}
      />,
    );
    expect(screen.queryByRole("button", { name: "Replaced by citation 2" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "outdated, show details" }));
    fireEvent.click(screen.getByRole("button", { name: "Replaced by citation 2" }));
    expect(screen.getByRole("dialog", { name: "Citation 2" })).toBeTruthy();
  });

  it("keeps a conflicting claim's reason and the founder's pick behind its label", () => {
    const reason =
      "Official pages disagree: $59 (fernly.example/pricing, no date); $49 (fernly.example/faq, no date)";
    render(<EvidenceMatrix runId="r1" claims={[claim({ label: "conflicting", reason, founder_pick: 7 })]} />);
    const cell = screen.getByRole("cell", { name: /\$49 per seat/ });
    expect(within(cell).queryByText(reason)).toBeNull();
    fireEvent.click(within(cell).getByRole("button", { name: "conflicting, show details" }));
    expect(within(cell).getByText(reason)).toBeTruthy();
    expect(within(cell).getByText("Your pick on its review card; not verified by the agent")).toBeTruthy();
  });

  it("shows a claim the founder called not a real conflict as your call, never conflicting or verified", () => {
    const reason =
      "Official pages disagree: $59 (fernly.example/pricing, no date); $49 (fernly.example/faq, no date)";
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[claim({ label: "conflicting", reason, founder_pick: null, founder_dismissed: true })]}
      />,
    );
    const cell = screen.getByRole("cell", { name: /\$49 per seat/ });
    expect(within(cell).queryByText("conflicting")).toBeNull();
    expect(within(cell).queryByText("verified")).toBeNull();
    fireEvent.click(within(cell).getByRole("button", { name: "your call, show details" }));
    expect(
      within(cell).getByText("Your call on its review card: not a real conflict; not verified by the agent"),
    ).toBeTruthy();
  });

  it("shows a quiet dash, named not found, for a competitor with no claim in a row", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[claim({}), claim({ id: "c2", company: "Tallowbot", kind: "included", citation: 2 })]}
      />,
    );
    const cells = screen.getAllByRole("cell", { name: "Not found" });
    expect(cells.length).toBe(2);
    expect(cells.every((c) => c.textContent === "Not found—")).toBe(true);
    // The dash is bold and dark, so an empty cell reads as a gap, not as faded text.
    const dash = within(cells[0]).getByText("—");
    expect(dash.className).toContain("font-bold");
    expect(dash.className).toContain("text-ink-strong");
  });

  it("sums up each row in its header: how many competitors it was found for", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[claim({}), claim({ id: "c2", company: "Tallowbot", kind: "included", citation: 2 })]}
      />,
    );
    const price = screen.getByRole("rowheader", { name: /Plan price/ });
    expect(within(price).getByText("1 of 2 found")).toBeTruthy();
  });

  it("keeps the competitor names in a header row that sticks while the table scrolls", () => {
    render(<EvidenceMatrix runId="r1" claims={[claim({})]} />);
    expect(screen.getByRole("columnheader", { name: "Fernly" }).className).toMatch(/sticky top-0/);
  });

  it("shows rows for price, included usage, free quota and key features, each value with its plan", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[
          claim({}),
          claim({
            id: "c2",
            citation: 2,
            kind: "included",
            inclusion: "usage",
            value_text: "2,000 conversations / month",
          }),
          claim({ id: "c3", citation: 3, kind: "included", inclusion: "seats", value_text: "Up to 3 seats" }),
          claim({
            id: "c4",
            citation: 4,
            kind: "included",
            inclusion: "free quota",
            plan: "Free",
            value_text: "100 conversations / month",
          }),
          claim({
            id: "c5",
            citation: 5,
            kind: "included",
            inclusion: "feature",
            value_text: "Custom branding",
          }),
        ]}
      />,
    );
    const rows = screen.getAllByRole("rowheader").map((h) => h.firstChild?.textContent);
    expect(rows).toEqual(["Plan price", "Included usage", "Free quota", "Key features"]);
    const usage = screen.getByRole("row", { name: /Included usage/ });
    expect(within(usage).getByText("2,000 conversations / month")).toBeTruthy();
    expect(within(usage).getByText("Up to 3 seats")).toBeTruthy();
    const free = screen.getByRole("row", { name: /Free quota/ });
    expect(within(free).getByText("Free")).toBeTruthy(); // the plan's name, above its values
    expect(within(free).getByRole("button", { name: "Citation 4" })).toBeTruthy();
    const features = screen.getByRole("row", { name: /Key features/ });
    expect(within(features).getByText("Custom branding")).toBeTruthy();
    expect(within(features).getByText("verified")).toBeTruthy();
  });

  it("groups a competitor's prices by plan, cheapest first, monthly above yearly, each saying how it is billed", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[
          claim({
            id: "a",
            citation: 1,
            plan: "Organization",
            value_text: "$29",
            amount: "29",
            billing: "annual",
          }),
          claim({
            id: "b",
            citation: 2,
            plan: "Startup",
            value_text: "$19",
            amount: "19",
            billing: "annual",
          }),
          claim({
            id: "c",
            citation: 3,
            plan: "Organization",
            value_text: "$39",
            amount: "39",
            billing: "monthly",
          }),
          claim({
            id: "d",
            citation: 4,
            plan: "Startup",
            value_text: "$29",
            amount: "29",
            billing: "monthly",
          }),
        ]}
      />,
    );
    const price = screen.getByRole("row", { name: /Plan price/ });
    expect(
      within(price)
        .getAllByText(/^(Startup|Organization|\$\d+|monthly|yearly)$/)
        .map((e) => e.textContent),
    ).toEqual([
      "Startup",
      "$29",
      "monthly",
      "$19",
      "yearly",
      "Organization",
      "$39",
      "monthly",
      "$29",
      "yearly",
    ]);
  });

  describe("the needs-attention filter", () => {
    const mixed = () => [
      claim({}),
      claim({
        id: "c2",
        citation: 2,
        kind: "basic",
        value_text: "Loved by 10k teams",
        label: "company-claimed",
      }),
      claim({
        id: "c3",
        citation: 3,
        company: "Tallowbot",
        value_text: "No public price",
        label: "unknown",
        reason: "Contact sales",
      }),
      claim({ id: "c4", citation: 4, company: "Tallowbot", kind: "included", value_text: "5 seats" }),
    ];
    const pressed = (name: string) => screen.getByRole("button", { name }).getAttribute("aria-pressed");
    const rowNames = () => screen.getAllByRole("rowheader").map((h) => h.firstChild?.textContent);

    it("shows everything at first, with how many facts need attention", () => {
      render(<EvidenceMatrix runId="r1" claims={mixed()} />);
      expect(pressed("Everything")).toBe("true");
      expect(screen.getByText("2 facts need attention")).toBeTruthy();
      expect(screen.getByText("5 seats")).toBeTruthy();
    });

    it("hides rows and cells without a conflicting, outdated, unknown or company-claimed fact", () => {
      render(<EvidenceMatrix runId="r1" claims={mixed()} />);
      fireEvent.click(screen.getByRole("button", { name: "Needs attention" }));
      expect(pressed("Needs attention")).toBe("true");
      expect(screen.queryByText("5 seats")).toBeNull();
      expect(screen.queryByText("$49 per seat / month")).toBeNull();
      expect(screen.getByText("Loved by 10k teams")).toBeTruthy();
      expect(screen.getByText("No public price")).toBeTruthy();
      expect(rowNames()).toEqual(["Plan price", "Company facts"]);
      // The found count is about every fact, so it hides while filtered.
      expect(screen.queryByText(/of 2 found/)).toBeNull();
    });

    it("remembers the choice in the browser", () => {
      render(<EvidenceMatrix runId="r1" claims={mixed()} />);
      fireEvent.click(screen.getByRole("button", { name: "Needs attention" }));
      cleanup();
      render(<EvidenceMatrix runId="r1" claims={mixed()} />);
      expect(pressed("Needs attention")).toBe("true");
    });

    it("still works when the browser blocks storage", () => {
      const blocked = () => {
        throw new Error("blocked");
      };
      vi.spyOn(Storage.prototype, "getItem").mockImplementation(blocked);
      vi.spyOn(Storage.prototype, "setItem").mockImplementation(blocked);
      render(<EvidenceMatrix runId="r1" claims={mixed()} />);
      fireEvent.click(screen.getByRole("button", { name: "Needs attention" }));
      expect(screen.queryByText("5 seats")).toBeNull();
    });

    it("says so in the column of a competitor with nothing that needs attention, instead of leaving it blank", () => {
      const all = [...mixed(), claim({ id: "c5", citation: 5, company: "Quillo", value_text: "$9 / month" })];
      render(<EvidenceMatrix runId="r1" claims={all} />);
      fireEvent.click(screen.getByRole("button", { name: "Needs attention" }));
      expect(screen.getByRole("columnheader", { name: "Quillo" })).toBeTruthy();
      expect(screen.getAllByText("Nothing needs attention")).toHaveLength(1);
      expect(screen.queryByText("$9 / month")).toBeNull();
    });

    it("says so when nothing needs attention", () => {
      render(<EvidenceMatrix runId="r1" claims={[claim({})]} />);
      fireEvent.click(screen.getByRole("button", { name: "Needs attention" }));
      expect(screen.getByText("No fact needs attention.")).toBeTruthy();
      expect(screen.queryByRole("table")).toBeNull();
    });
  });

  describe("on a phone", () => {
    const phone = () =>
      vi.stubGlobal("matchMedia", (query: string) => ({
        matches: false,
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
      }));

    it("shows one card per competitor listing its rows, with the same labels and cites, instead of a table", () => {
      phone();
      render(
        <EvidenceMatrix
          runId="r1"
          claims={[claim({}), claim({ id: "c2", company: "Tallowbot", kind: "included", citation: 2 })]}
        />,
      );
      expect(screen.queryByRole("table")).toBeNull();
      const fernly = screen.getByRole("article", { name: "Fernly" });
      expect(within(fernly).getByText("Plan price")).toBeTruthy();
      expect(within(fernly).getByText("$49 per seat / month")).toBeTruthy();
      expect(within(fernly).getByText("verified")).toBeTruthy();
      expect(within(fernly).getByRole("button", { name: "Citation 1" })).toBeTruthy();
      expect(within(fernly).getByText("Not found")).toBeTruthy();
      expect(within(fernly).getByText("1 of 2 found")).toBeTruthy();
      expect(screen.getByRole("article", { name: "Tallowbot" })).toBeTruthy();
    });

    it("applies the same filter to the cards", () => {
      phone();
      render(
        <EvidenceMatrix
          runId="r1"
          claims={[
            claim({}),
            claim({ id: "c2", citation: 2, company: "Tallowbot", label: "unknown", reason: "Contact sales" }),
          ]}
        />,
      );
      fireEvent.click(screen.getByRole("button", { name: "Needs attention" }));
      // Fernly keeps its card, saying nothing there needs attention, so no competitor seems to vanish.
      const fernly = screen.getByRole("article", { name: "Fernly" });
      expect(within(fernly).getByText("Nothing needs attention")).toBeTruthy();
      expect(within(fernly).queryByText("$49 per seat / month")).toBeNull();
      expect(screen.getByRole("article", { name: "Tallowbot" })).toBeTruthy();
    });
  });
});
