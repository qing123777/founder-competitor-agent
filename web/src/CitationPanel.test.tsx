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

/** Opens a folded section, as a click on its summary does in a browser. */
const openFold = (title: string) => {
  const fold = screen.getByText(title).closest("details") as HTMLDetailsElement;
  fold.open = true;
  fireEvent(fold, new Event("toggle"));
};

describe("CitationPanel", () => {
  afterEach(cleanup);

  it("shows the fact, its label and reason, and the page's lines around the quote first", async () => {
    render(
      <CitationPanel
        claim={claim({ reason: "Official pricing page" })}
        loadSavedPage={async () => PAGE}
        onClose={() => {}}
      />,
    );
    expect(screen.getByRole("dialog", { name: "Citation 1" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: /Fernly · Pro/ })).toBeTruthy();
    expect(screen.getByText("Official pricing page")).toBeTruthy();
    const mark = await screen.findByText("$49 per seat / month, billed monthly", { selector: "mark" });
    // The lines around it, not the whole page: the saved copy stays folded.
    expect(mark.parentElement?.textContent).toBe(PAGE);
    expect(document.querySelector(".saved-page")).toBeNull();
    expect((screen.getByText("How it was checked").closest("details") as HTMLDetailsElement).open).toBe(
      false,
    );
  });

  it("shows a conflict the founder called not real as their call, not as conflicting", () => {
    render(
      <CitationPanel
        claim={claim({ label: "conflicting", founder_dismissed: true })}
        loadSavedPage={async () => PAGE}
        onClose={() => {}}
      />,
    );
    expect(screen.getByText("your call")).toBeTruthy();
    expect(screen.queryByText("conflicting")).toBeNull();
  });

  it("shows our saved page with the quote highlighted once its fold is opened", async () => {
    const load = vi.fn(async () => PAGE);
    const { container } = render(<CitationPanel claim={claim()} loadSavedPage={load} onClose={() => {}} />);
    await screen.findByText("$49 per seat / month, billed monthly", { selector: "mark" });
    openFold("Our saved copy of the page");
    expect(container.querySelector(".saved-page")?.textContent).toBe(PAGE);
    expect(load).toHaveBeenCalledWith(7);
  });

  it("shows the date the page states, or that it states none", () => {
    const dated = claim({ source: { ...claim().source, page_date: "2026-10-01" } });
    const { rerender } = render(
      <CitationPanel claim={dated} loadSavedPage={async () => PAGE} onClose={() => {}} />,
    );
    expect(screen.getByText(/page dated 2026-10-01/)).toBeTruthy();
    rerender(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={() => {}} />);
    expect(screen.getByText(/no date on the page/)).toBeTruthy();
  });

  it("shows the page without a highlight and says so when the quote is not on it", async () => {
    render(
      <CitationPanel
        claim={claim({ quote: "Only $49 forever" })}
        loadSavedPage={async () => PAGE}
        onClose={() => {}}
      />,
    );
    expect(await screen.findByText("“Only $49 forever”")).toBeTruthy();
    openFold("Our saved copy of the page");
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

  it("shows the source type, its site and the read time in one line", () => {
    render(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={() => {}} />);
    expect(screen.getByText(/Official page on fernly\.example/)).toBeTruthy();
    const time = screen.getByText((_, el) => el?.tagName === "TIME");
    expect(time.getAttribute("datetime")).toBe("2026-11-22T09:30:00+00:00");
  });

  it("says there is no live page to open, and no saved page, for a blocked source", () => {
    const load = vi.fn(async () => PAGE);
    render(<CitationPanel claim={blocked()} loadSavedPage={load} onClose={() => {}} />);
    expect(screen.queryByRole("link", { name: /Open the live page/ })).toBeNull();
    expect(screen.getByText(/No live page to open/)).toBeTruthy();
    openFold("Our saved copy of the page");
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
    openFold("Our saved copy of the page");
    expect(screen.getByText(/No saved page/)).toBeTruthy();
    expect(load).not.toHaveBeenCalled();
  });

  it("shows what the evaluator agent did under How it was checked", () => {
    render(<CitationPanel claim={claim()} loadSavedPage={async () => PAGE} onClose={() => {}} />);
    openFold("How it was checked");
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
    openFold("Our saved copy of the page");
    expect(await screen.findByText("Could not load the saved page (500).")).toBeTruthy();
  });
});
