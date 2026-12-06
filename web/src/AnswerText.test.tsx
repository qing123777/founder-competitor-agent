import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AnswerText } from "./AnswerText";

const show = (text: string, citations: number[] = []) =>
  render(
    <AnswerText
      text={text}
      citations={citations}
      openCitation={null}
      canOpen={(n) => n === 1}
      onOpen={vi.fn()}
    />,
  );

describe("AnswerText", () => {
  afterEach(cleanup);

  it("makes a cite button only of a number with a claim, and leaves any other [n] as text", () => {
    const { container } = show("Per seat [1], per use [7].", [9]);

    expect(screen.getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual(["Citation 1"]);
    expect(container.textContent).toContain("per use [7].");
    expect(container.textContent).toContain("[9]");
  });

  it("never puts a cite button inside link text or a table's header row", () => {
    const { container } = show(
      "See [the pricing page [1]](https://fernly.example/pricing).\n\n| Plan [1] | Price |\n|---|---|\n| Pro | $49 [1] |",
    );

    const link = screen.getByRole("link");
    expect(link.querySelector("button")).toBeNull();
    expect(link.textContent).toBe("the pricing page [1]");
    const header = screen.getByRole("columnheader", { name: "Plan [1]" });
    expect(header.querySelector("button")).toBeNull();
    const cell = screen.getByRole("cell", { name: /\$49/ });
    expect(within(cell).getByRole("button", { name: "Citation 1" })).toBeTruthy();
    expect(container.querySelectorAll("button")).toHaveLength(1);
  });

  it("renders no raw HTML, no image and no javascript: link", () => {
    const { container } = show(
      '<b>bold</b> <script>alert(1)</script> <img src="x" onerror="alert(1)">\n\n![a picture](https://fernly.example/p.png)\n\n[click me](javascript:alert(1))',
    );

    expect(container.querySelector("b, script, img, iframe")).toBeNull();
    expect(container.querySelector("[onerror]")).toBeNull();
    for (const a of container.querySelectorAll("a")) {
      expect(a.getAttribute("href") ?? "").not.toMatch(/^\s*javascript:/i);
    }
  });
});
