import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RunFailed } from "./RunFailed";

describe("RunFailed", () => {
  afterEach(cleanup);

  it("keeps the reason and offers a next step: try again or start a new run", async () => {
    const onRetry = vi.fn(async () => {});
    render(<RunFailed reason="The model did not answer" onRetry={onRetry} />);

    expect(screen.getByRole("alert").textContent).toBe("The run failed: The model did not answer");
    expect(screen.getByRole("link", { name: "Start a new run" }).getAttribute("href")).toBe("#/");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("says why when trying again fails", async () => {
    render(
      <RunFailed
        reason={null}
        onRetry={async () => {
          throw new Error("Server unreachable");
        }}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Server unreachable")).toBeTruthy();
  });
});
