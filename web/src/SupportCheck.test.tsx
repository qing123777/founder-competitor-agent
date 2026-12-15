import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { SupportCheck } from "./SupportCheck";

describe("SupportCheck", () => {
  afterEach(cleanup);

  it("shows what the evaluator agent found, with the NLI score", () => {
    render(<SupportCheck check={{ quote_found: true, numbers_match: true, nli_score: 0.93 }} />);
    expect(screen.getByRole("heading", { name: "What the evaluator agent did" })).toBeTruthy();
    expect(screen.getByText("Quote on the saved page: yes")).toBeTruthy();
    expect(screen.getByText("Numbers match the quote: yes")).toBeTruthy();
    expect(screen.getByText("NLI support score: 0.93")).toBeTruthy();
  });

  it("shows only the quote result when the quote was not on the page", () => {
    render(<SupportCheck check={{ quote_found: false, numbers_match: null, nli_score: null }} />);
    expect(screen.getByText("Quote on the saved page: no")).toBeTruthy();
    expect(screen.queryByText(/NLI support score/)).toBeNull();
  });

  it("says the value was word for word in the quote when no NLI model was asked", () => {
    render(
      <SupportCheck
        check={{ quote_found: true, numbers_match: true, nli_score: null, value_in_quote: true }}
      />,
    );
    expect(screen.getByText("Value written word for word in the quote: yes")).toBeTruthy();
    expect(screen.queryByText(/NLI support score/)).toBeNull();
  });

  it("shows how many search rounds the claim used", () => {
    render(<SupportCheck check={{ quote_found: true, numbers_match: true, nli_score: 0.93 }} rounds={2} />);
    expect(screen.getByText("Search rounds used: 2")).toBeTruthy();
  });

  it("says when the evaluator agent did not check the claim", () => {
    render(<SupportCheck check={null} />);
    expect(screen.getByText("Not checked by the evaluator agent")).toBeTruthy();
  });
});
