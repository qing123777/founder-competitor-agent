import { describe, expect, it } from "vitest";
import { findQuote, liveQuoteUrl } from "./citation";

describe("findQuote", () => {
  it("finds the quote's place in the saved page text", () => {
    const text = "Pricing\nPro\n$49 per seat / month, billed monthly\nTalk to us";
    const range = findQuote(text, "$49 per seat / month, billed monthly");
    expect(range && text.slice(range[0], range[1])).toBe("$49 per seat / month, billed monthly");
  });

  it("ignores case, runs of whitespace, curly quotes, dash styles and table cell borders, like the quote check", () => {
    const text = "Plans\nPro | $49 per  seat | “Best for teams” – monthly\nEnd";
    const range = findQuote(text, 'pro $49 per seat "Best for teams" - Monthly');
    expect(range && text.slice(range[0], range[1])).toBe("Pro | $49 per  seat | “Best for teams” – monthly");
  });

  it("gives nothing when the quote is not on the page", () => {
    expect(findQuote("Pricing\nPro $59", "$49 per seat")).toBeNull();
    expect(findQuote("Pricing", "  ")).toBeNull();
  });
});

describe("liveQuoteUrl", () => {
  it("adds a text fragment for the quote, with dashes and commas percent-encoded", () => {
    expect(liveQuoteUrl("https://fernly.example/pricing", "$49 per seat - monthly, billed")).toBe(
      "https://fernly.example/pricing#:~:text=%2449%20per%20seat%20%2D%20monthly%2C%20billed",
    );
  });

  it("uses the first and last table cell as start and end, since a fragment term must stay in one block", () => {
    expect(liveQuoteUrl("https://fernly.example/pricing", "Pro | $49 per seat | monthly")).toBe(
      "https://fernly.example/pricing#:~:text=Pro,monthly",
    );
  });

  it("keeps an existing anchor and replaces an old text fragment", () => {
    expect(liveQuoteUrl("https://fernly.example/pricing#plans", "Pro")).toBe(
      "https://fernly.example/pricing#plans:~:text=Pro",
    );
    expect(liveQuoteUrl("https://fernly.example/pricing#:~:text=old", "Pro")).toBe(
      "https://fernly.example/pricing#:~:text=Pro",
    );
  });

  it("keeps everything after the first # in the anchor", () => {
    expect(liveQuoteUrl("https://fernly.example/app#/pricing#plans", "Pro")).toBe(
      "https://fernly.example/app#/pricing#plans:~:text=Pro",
    );
  });

  it("gives the plain page link when there is no quote", () => {
    expect(liveQuoteUrl("https://fernly.example/pricing", "")).toBe("https://fernly.example/pricing");
  });
});

describe("liveQuoteUrl from the saved page", () => {
  const url = "https://fernly.example/pricing";
  const fragment = (quote: string, saved: string) => liveQuoteUrl(url, quote, saved).split(":~:text=")[1];

  it("uses the quote as it is on the page, not as the model wrote it", () => {
    const saved = "# Pricing\n\nPro\n\n“Unlimited” seats – $49 per month, billed monthly";
    expect(fragment('"unlimited" seats - $49 per month', saved)).toBe(
      "%E2%80%9CUnlimited%E2%80%9D%20seats%20%E2%80%93%20%2449%20per%20month",
    );
  });

  it("keeps a quote inside one block whole, and leaves Markdown markers out", () => {
    const saved = "## Basic\n\n- $19 per seat\n\n## Pro\n\n- $49 per seat";
    expect(fragment("$49 per seat", saved)).toBe("%2449%20per%20seat");
  });

  it("spans blocks with a start and an end term, each inside one block", () => {
    const saved = "## Pro\n\n$49 per seat / month";
    expect(fragment("Pro $49 per seat / month", saved)).toBe("Pro,month");
    const table =
      "| Plan | Monthly | Yearly |\n| --- | --- | --- |\n| Pro | $49 | $470 |\n| Team | $99 | $950 |";
    expect(fragment("Team | $99 | $950", table)).toBe("Team,%24950");
  });

  it("adds the words before the quote when its start term matches earlier on the page", () => {
    const saved = "Team plans\n\n| Team | $99 | $950 |";
    expect(fragment("Team | $99 | $950", saved)).toBe("plans-,Team,%24950");
    const busy = "| Team | $99 | $990 |\n| Team | $99 | $950 |";
    expect(fragment("Team | $99 | $950", busy)).toBe("%24990-,Team,%24950");
  });

  it("splits only table rows into cells, not a line that has a | in its text", () => {
    expect(fragment("Team plans from $49", "Compare Pro | Team plans from $49")).toBe(
      "Team%20plans%20from%20%2449",
    );
  });

  it("percent-encodes dashes, commas and ampersands", () => {
    const saved = "Teams & agencies - $29/mo, billed annually";
    expect(fragment("Teams & agencies - $29/mo, billed annually", saved)).toBe(
      "Teams%20%26%20agencies%20%2D%20%2429%2Fmo%2C%20billed%20annually",
    );
  });

  it("falls back to the quote itself when the saved page does not hold it", () => {
    expect(fragment("Pro | $49 | monthly", "Pricing")).toBe("Pro,monthly");
  });
});
