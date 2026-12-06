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
  afterEach(cleanup);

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
  });

  it("shows the reason next to an unknown label", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[claim({ label: "unknown", reason: "Quote not found on the page" })]}
      />,
    );
    expect(screen.getByText("Quote not found on the page")).toBeTruthy();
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

  it("shows the newer value first and the outdated one as a note linking to the claim that replaces it", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Response.json({ text: "Pro: $59 per seat / month" })),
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
    const values = within(cell).getAllByText(/per seat \/ month$/, { selector: ".value" });
    expect(values.map((v) => v.textContent)).toEqual(["$59 per seat / month", "$49 per seat / month"]);
    expect(within(cell).getByText(reason)).toBeTruthy();

    fireEvent.click(within(cell).getByRole("button", { name: "Replaced by citation 2" }));
    expect(screen.getByRole("dialog", { name: "Citation 2" })).toBeTruthy();
    vi.unstubAllGlobals();
  });

  it("shows the reason of a conflicting claim in its cell", () => {
    const reason =
      "Official pages disagree: $59 (fernly.example/pricing, no date); $49 (fernly.example/faq, no date)";
    render(<EvidenceMatrix runId="r1" claims={[claim({ label: "conflicting", reason })]} />);
    expect(within(screen.getByRole("cell", { name: /\$49 per seat/ })).getByText(reason)).toBeTruthy();
  });

  it("says not found for a competitor with no claim in a row", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[claim({}), claim({ id: "c2", company: "Tallowbot", kind: "included", citation: 2 })]}
      />,
    );
    expect(screen.getAllByText("Not found").length).toBe(2);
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
    const rows = screen.getAllByRole("rowheader").map((h) => h.textContent);
    expect(rows).toEqual(["Plan price", "Included usage", "Free quota", "Key features"]);
    const usage = screen.getByRole("row", { name: /Included usage/ });
    expect(within(usage).getByText("2,000 conversations / month")).toBeTruthy();
    expect(within(usage).getByText("Up to 3 seats")).toBeTruthy();
    const free = screen.getByRole("row", { name: /Free quota/ });
    expect(within(free).getByText("Free:")).toBeTruthy();
    expect(within(free).getByRole("button", { name: "Citation 4" })).toBeTruthy();
    const features = screen.getByRole("row", { name: /Key features/ });
    expect(within(features).getByText("Custom branding")).toBeTruthy();
    expect(within(features).getByText("verified")).toBeTruthy();
  });
});
