import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StageTrack } from "./StageTrack";

afterEach(cleanup);

describe("StageTrack", () => {
  it("marks the current stage, ticks the ones before it, and stays still when the page opens on it", () => {
    render(<StageTrack stage={2} />);
    const steps = screen.getByRole("navigation", { name: "Run stages" });
    expect(steps.querySelector("[aria-current=step]")?.textContent).toBe("2Check prices");
    expect(steps.textContent).toContain("Choose competitors");
    expect(screen.queryByRole("status")).toBeNull(); // no banner: nothing moved on this page
  });

  it("says what happens now when the run moves to its next stage", () => {
    const { rerender } = render(<StageTrack stage={1} />);
    rerender(<StageTrack stage={2} />);
    expect(screen.getByRole("status").textContent).toMatch(/^Step 2 of 3 · Scout is reading/);
    rerender(<StageTrack stage={3} />);
    expect(screen.queryByRole("status")).toBeNull(); // the results need no banner: the page shows them
  });

  it("on a finished run, makes each step a button that opens its page and marks the page shown", () => {
    const onPage = vi.fn();
    render(<StageTrack stage={3} page={2} onPage={onPage} />);
    const steps = screen.getByRole("navigation", { name: "Run stages" });
    expect(within(steps).getAllByRole("button")).toHaveLength(3);
    expect(within(steps).getByRole("button", { name: "Check prices" }).getAttribute("aria-current")).toBe(
      "page",
    );
    fireEvent.click(within(steps).getByRole("button", { name: "Choose competitors" }));
    expect(onPage).toHaveBeenCalledWith(1);
  });
});
