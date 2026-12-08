import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { StartIntro } from "./StartIntro";

describe("StartIntro", () => {
  afterEach(cleanup);

  it("asks what the founder prices and says, in one quiet line, what kind of product it covers", () => {
    render(<StartIntro />);
    expect(screen.getByRole("heading", { name: "What are you pricing?" })).toBeTruthy();
    expect(screen.getByText("For AI agent products only.")).toBeTruthy();
  });
});
