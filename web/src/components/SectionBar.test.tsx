import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RESULT_SECTIONS, SectionBar, SectionNumber, SectionNumbers } from "./SectionBar";

afterEach(cleanup);

describe("SectionBar", () => {
  it("lists the page's sections in order, marks the first, and scrolls to one on click", () => {
    const target = document.createElement("section");
    target.id = "evidence-matrix";
    target.scrollIntoView = vi.fn();
    document.body.append(target);

    render(<SectionBar />);
    const bar = screen.getByRole("navigation", { name: "On this page" });
    const buttons = within(bar).getAllByRole("button");
    expect(buttons.map((b) => b.textContent)).toEqual([
      "11. At a glance", // the badge, then the number again for screen readers
      "22. What your competitors charge",
      "33. Evidence matrix",
      "44. Follow-up questions",
    ]);
    expect(buttons[0].getAttribute("aria-current")).toBe("true");

    fireEvent.click(screen.getByRole("button", { name: "3. Evidence matrix" }));
    expect(target.scrollIntoView).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "3. Evidence matrix" }).getAttribute("aria-current")).toBe(
      "true",
    );
    target.remove();
  });

  it("goes to a section its own way when one is given, as the matrix must first show every fact", () => {
    const seeEvidence = vi.fn();
    render(<SectionBar jump={{ "evidence-matrix": seeEvidence }} />);
    fireEvent.click(screen.getByRole("button", { name: "3. Evidence matrix" }));
    expect(seeEvidence).toHaveBeenCalledOnce();
  });

  it("marks the last section on the page once the page is scrolled to its end", async () => {
    const ids = ["at-a-glance", "competitor-prices", "follow-up"];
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
        screen.getByRole("button", { name: "4. Follow-up questions" }).getAttribute("aria-current"),
      ).toBe("true"),
    );
    for (const el of els) el.remove();
  });

  it("keeps a clicked section lit at the page's end until the reader scrolls by hand", async () => {
    const ids = ["at-a-glance", "competitor-prices", "evidence-matrix", "follow-up"];
    const els = ids.map((id, i) => {
      const el = document.createElement("section");
      el.id = id;
      el.scrollIntoView = vi.fn();
      el.getBoundingClientRect = () => ({ top: -500 + i * 100 }) as DOMRect;
      document.body.append(el);
      return el;
    });
    Object.defineProperty(document.documentElement, "scrollHeight", { configurable: true, value: 1000 });
    Object.defineProperty(window, "scrollY", { configurable: true, value: 1000 - window.innerHeight });
    render(<SectionBar />);
    fireEvent.click(screen.getByRole("button", { name: "3. Evidence matrix" }));
    fireEvent.scroll(window); // the smooth scroll it starts
    await new Promise((r) => requestAnimationFrame(r));
    expect(screen.getByRole("button", { name: "3. Evidence matrix" }).getAttribute("aria-current")).toBe(
      "true",
    );
    fireEvent.wheel(window);
    fireEvent.scroll(window);
    await vi.waitFor(() =>
      expect(
        screen.getByRole("button", { name: "4. Follow-up questions" }).getAttribute("aria-current"),
      ).toBe("true"),
    );
    for (const el of els) el.remove();
  });

  it("shows a section's number before its heading, from the page's list", () => {
    render(
      <SectionNumbers.Provider value={RESULT_SECTIONS}>
        <h2>
          <SectionNumber id="evidence-matrix" />
          Evidence matrix
        </h2>
        <h3>
          <SectionNumber id="not-on-this-page" />
          Other
        </h3>
      </SectionNumbers.Provider>,
    );
    expect(screen.getByRole("heading", { name: "Evidence matrix" }).textContent).toBe("3Evidence matrix");
    expect(screen.getByRole("heading", { name: "Other" }).textContent).toBe("Other");
  });
});
