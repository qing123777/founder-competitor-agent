import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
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
  ...over,
});

describe("EvidenceMatrix", () => {
  it("shows one column per competitor and the claim's value, label and citation in its cell", () => {
    render(<EvidenceMatrix claims={[claim({})]} />);
    const cell = screen.getByRole("cell", { name: /\$49 per seat/ });
    expect(screen.getByRole("columnheader", { name: "Fernly" })).toBeTruthy();
    expect(within(cell).getByText("verified")).toBeTruthy();
    expect(within(cell).getByRole("button", { name: "Citation 1" })).toBeTruthy();
  });

  it("shows the reason next to an unknown label", () => {
    render(<EvidenceMatrix claims={[claim({ label: "unknown", reason: "Quote not found on the page" })]} />);
    expect(screen.getByText("Quote not found on the page")).toBeTruthy();
  });

  it("says not found for a competitor with no claim in a row", () => {
    render(
      <EvidenceMatrix
        claims={[claim({}), claim({ id: "c2", company: "Tallowbot", kind: "included", citation: 2 })]}
      />,
    );
    expect(screen.getAllByText("Not found").length).toBe(2);
  });
});
