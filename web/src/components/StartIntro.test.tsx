import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { StartIntro } from "./StartIntro";

describe("StartIntro", () => {
  afterEach(cleanup);

  it("asks what the founder prices and says, in one quiet line, what kind of product it works best for", () => {
    render(<StartIntro />);
    expect(screen.getByRole("heading", { name: "What are you pricing?" })).toBeTruthy();
    expect(screen.getByText("Works best for AI agent products.")).toBeTruthy();
  });
});
