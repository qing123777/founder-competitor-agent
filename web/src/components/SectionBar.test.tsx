import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SectionBar } from "./SectionBar";

afterEach(cleanup);

describe("SectionBar", () => {
  it("lists the page's sections in order, marks the first, and scrolls to one on click", () => {
    const target = document.createElement("section");
    target.id = "evidence-matrix";
    target.scrollIntoView = vi.fn();
    document.body.append(target);

    render(<SectionBar />);
    const bar = screen.getByRole("navigation", { name: "On this page" });
    const buttons = Array.from(bar.querySelectorAll("button"));
    expect(buttons.map((b) => b.textContent)).toEqual([
      "1. What You Asked For",
      "2. At a glance",
      "3. What your competitors charge",
      "4. Evidence matrix",
      "5. Follow-up questions",
    ]);
    expect(buttons[0].getAttribute("aria-current")).toBe("true");

    fireEvent.click(screen.getByRole("button", { name: "4. Evidence matrix" }));
    expect(target.scrollIntoView).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "4. Evidence matrix" }).getAttribute("aria-current")).toBe(
      "true",
    );
    target.remove();
  });

  it("goes to a section its own way when one is given, as the matrix must first show every fact", () => {
    const seeEvidence = vi.fn();
    render(<SectionBar jump={{ "evidence-matrix": seeEvidence }} />);
    fireEvent.click(screen.getByRole("button", { name: "4. Evidence matrix" }));
    expect(seeEvidence).toHaveBeenCalledOnce();
  });

  it("marks the last section on the page once the page is scrolled to its end", async () => {
    const ids = ["what-you-asked", "competitor-prices", "follow-up"];
    const els = ids.map((id, i) => {
      const el = document.createElement("section");
      el.id = id;
      el.getBoundingClientRect = () => ({ top: 2000 + i * 500 }) as DOMRect;
      document.body.append(el);
      return el;
    });
    Object.defineProperty(document.documentElement, "scrollHeight", { configurable: true, value: 1000 });
    Object.defineProperty(window, "scrollY", { configurable: true, value: 1000 - window.innerHeight });
    render(<SectionBar />);
    fireEvent.scroll(window);
    await vi.waitFor(() =>
      expect(
        screen.getByRole("button", { name: "5. Follow-up questions" }).getAttribute("aria-current"),
      ).toBe("true"),
    );
    for (const el of els) el.remove();
  });
});
