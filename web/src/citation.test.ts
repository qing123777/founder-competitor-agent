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
