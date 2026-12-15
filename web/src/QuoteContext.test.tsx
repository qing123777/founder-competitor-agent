import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { keepLineBreaks, QuoteContext } from "./QuoteContext";

describe("QuoteContext", () => {
  afterEach(cleanup);

  it("highlights the quote and keeps the page's headings and line breaks", () => {
    const { container } = render(
      <QuoteContext before={"## Pricing\nPro\n"} quote="$49 per seat / month" after={"\nTalk to sales"} />,
    );
    expect(screen.getByRole("heading", { name: "Pricing", level: 2 })).toBeTruthy();
    expect(screen.getByText("$49 per seat / month", { selector: "mark" })).toBeTruthy();
    expect(container.querySelectorAll("br").length).toBe(2);
  });

  it("highlights a quote that spans bold text, in each piece", () => {
    const { container } = render(<QuoteContext before="Plan: " quote="**Pro** at $49" after=" a month" />);
    const marks = [...container.querySelectorAll("mark")].map((m) => m.textContent);
    expect(marks).toEqual(["Pro", " at $49"]);
    expect(container.querySelector("strong mark")?.textContent).toBe("Pro");
  });

  it("draws tables, and links open in a new tab", () => {
    render(
      <QuoteContext
        before={"| Plan | Price |\n| --- | --- |\n| "}
        quote="Team"
        after={" | [$99](https://x.example/p) |"}
      />,
    );
    expect(screen.getByRole("table")).toBeTruthy();
    expect(screen.getByText("Team", { selector: "mark" })).toBeTruthy();
    const link = screen.getByRole("link", { name: "$99" });
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
  });

  it("never draws raw HTML, images or script links", () => {
    const { container } = render(
      <QuoteContext
        before={'<b onclick="x()">bold</b> ![logo](https://x.example/a.png) [go](javascript:alert(1)) '}
        quote="$49"
        after=""
      />,
    );
    expect(container.querySelector("b, img, script")).toBeNull();
    expect(container.querySelector("a")?.getAttribute("href") ?? "").not.toContain("javascript");
  });

  it("keeps each line break except in tables and blank lines", () => {
    expect(keepLineBreaks("a\nb\n\n| x |\nc")).toBe("a  \nb  \n\n| x |\nc  ");
  });
});
