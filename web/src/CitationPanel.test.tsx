import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Claim } from "./api";
import { CitationPanel } from "./CitationPanel";

const PAGE = "Pricing\nPro\n$49 per seat / month, billed monthly\nTalk to sales";

const claim = (over: Partial<Claim> = {}): Claim => ({
  id: "c1",
  company: "Fernly",
  plan: "Pro",
  kind: "price",
  value_text: "$49 per seat / month",
  quote: "$49 per seat / month, billed monthly",
  label: "verified",
  reason: null,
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

const blocked = (): Claim =>
  claim({
    quote: "",
    label: "unknown",
    support_check: null,
    source: { ...claim().source, access_state: "blocked", has_saved_page: false },
  });

describe("CitationPanel", () => {
  afterEach(cleanup);

  it("shows our saved page with the quote highlighted", async () => {
    const load = vi.fn(async () => PAGE);
    const { container } = render(<CitationPanel claim={claim()} loadSavedPage={load} onClose={() => {}} />);
    expect(
      await screen.findByText("$49 per seat / month, billed monthly", { selector: "mark" }),
    ).toBeTruthy();
    expect(container.querySelector(".saved-page")?.textContent).toBe(PAGE);
    expect(load).toHaveBeenCalledWith(7);
  });

  it("shows the date the page states, or that it states none", () => {
    const dated = claim({ source: { ...claim().source, page_date: "2026-10-01" } });
    const { rerender } = render(
      <CitationPanel claim={dated} loadSavedPage={async () => PAGE} onClose={() => {}} />,
    );
    expect(screen.getByText("Page date").nextElementSibling?.textContent).toBe("2026-10-01");
    rerender(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={() => {}} />);
    expect(screen.getByText("Page date").nextElementSibling?.textContent).toBe("No date on the page");
  });

  it("shows the page without a highlight and says so when the quote is not on it", async () => {
    render(
      <CitationPanel
        claim={claim({ quote: "Only $49 forever" })}
        loadSavedPage={async () => PAGE}
        onClose={() => {}}
      />,
    );
    expect(await screen.findByText("The quote was not found on the saved page.")).toBeTruthy();
    expect(document.querySelector("mark")).toBeNull();
  });

  it("links to the live page scrolled to the quote", () => {
    render(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={() => {}} />);
    const link = screen.getByRole("link", { name: /Open the live page/ });
    expect(link.getAttribute("href")).toBe(
      "https://fernly.example/pricing#:~:text=%2449%20per%20seat%20%2F%20month%2C%20billed%20monthly",
    );
    expect(link.getAttribute("rel")).toContain("noopener");
  });

  it("builds the live link from the saved page once it has loaded, in the page's own words", async () => {
    const page = "Plans\n\n| Plan | Monthly |\n| --- | --- |\n| Team plans | from $99 |\n| Team | $99 |";
    render(
      <CitationPanel
        claim={claim({ quote: "team | $99" })}
        loadSavedPage={async () => page}
        onClose={() => {}}
      />,
    );
    const link = screen.getByRole("link", { name: /Open the live page/ });
    expect(link.getAttribute("href")).toBe("https://fernly.example/pricing#:~:text=team,%2499");
    await screen.findByText("Team | $99", { selector: "mark" });
    expect(link.getAttribute("href")).toBe("https://fernly.example/pricing#:~:text=%2499-,Team,%2499");
  });

  it("shows the source type, access state and read time", () => {
    render(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={() => {}} />);
    expect(screen.getByText("official")).toBeTruthy();
    expect(screen.getByText("readable")).toBeTruthy();
    const time = screen.getByText((_, el) => el?.tagName === "TIME");
    expect(time.getAttribute("datetime")).toBe("2026-11-22T09:30:00+00:00");
  });

  it("says there is no live page to open, and no saved page, for a blocked source", () => {
    const load = vi.fn(async () => PAGE);
    render(<CitationPanel claim={blocked()} loadSavedPage={load} onClose={() => {}} />);
    expect(screen.queryByRole("link", { name: /Open the live page/ })).toBeNull();
    expect(screen.getByText(/No live page to open/)).toBeTruthy();
    expect(screen.getByText(/No saved page/)).toBeTruthy();
    expect(load).not.toHaveBeenCalled();
  });

  it("says plainly an unreachable page could not be reached, with no saved page, and still links to it", () => {
    const load = vi.fn(async () => PAGE);
    const unreachable = claim({
      quote: "",
      label: "unknown",
      reason: "Page could not be read: the site answered HTTP 404",
      support_check: null,
      source: { ...claim().source, access_state: "unreachable", has_saved_page: false },
    });
    render(<CitationPanel claim={unreachable} loadSavedPage={load} onClose={() => {}} />);
    expect(screen.getByText(/could not reach this page when it tried: .*HTTP 404/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open the live page" }).getAttribute("href")).toBe(
      "https://fernly.example/pricing",
    );
    expect(screen.getByText(/No saved page/)).toBeTruthy();
    expect(load).not.toHaveBeenCalled();
  });

  it("shows what the evaluator agent did", () => {
    render(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={() => {}} />);
    expect(screen.getByText("Quote on the saved page: yes")).toBeTruthy();
    expect(screen.getByText("NLI support score: 0.97")).toBeTruthy();
  });

  it("closes with the close button or the Escape key", () => {
    const onClose = vi.fn();
    render(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={onClose} />);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("says when the saved page could not be loaded", async () => {
    render(
      <CitationPanel
        claim={claim()}
        loadSavedPage={async () => {
          throw new Error("Could not load the saved page (500).");
        }}
        onClose={() => {}}
      />,
    );
    expect(await screen.findByText("Could not load the saved page (500).")).toBeTruthy();
  });
});
