import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SectionBar } from "./SectionBar";

afterEach(cleanup);

describe("SectionBar", () => {
  it("lists the page's four sections in order, marks the first, and scrolls to one on click", () => {
    const target = document.createElement("section");
    target.id = "evidence-matrix";
    target.scrollIntoView = vi.fn();
    document.body.append(target);

    render(<SectionBar />);
    const bar = screen.getByRole("navigation", { name: "On this page" });
    const buttons = Array.from(bar.querySelectorAll("button"));
    expect(buttons.map((b) => b.textContent)).toEqual([
      "1. What You Asked For",
      "2. What your competitors charge",
      "3. Evidence matrix",
      "4. Follow-up questions",
    ]);
    expect(buttons[0].getAttribute("aria-current")).toBe("true");

    fireEvent.click(screen.getByRole("button", { name: "3. Evidence matrix" }));
    expect(target.scrollIntoView).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "3. Evidence matrix" }).getAttribute("aria-current")).toBe(
      "true",
    );
    target.remove();
  });
});
