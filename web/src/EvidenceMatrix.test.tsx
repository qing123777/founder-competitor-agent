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
  source_url: "https://fernly.example/pricing",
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

  it("says not found for a competitor with no claim in a row", () => {
    render(
      <EvidenceMatrix
        runId="r1"
        claims={[claim({}), claim({ id: "c2", company: "Tallowbot", kind: "included", citation: 2 })]}
      />,
    );
    expect(screen.getAllByText("Not found").length).toBe(2);
  });
});
