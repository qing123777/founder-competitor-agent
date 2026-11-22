import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Directory } from "./Directory";
import type { Directory as DirectoryData } from "./knowledgeApi";

const source = "https://fernly.example/pricing";
const data: DirectoryData = {
  companies: [
    {
      id: "fernly",
      name: "Fernly",
      facts: [
        { field: "what_it_does", value: "AI support agent", source_url: source, source_date: "2026-11-20" },
        { field: "pricing_page", value: source, source_url: source, source_date: "2026-11-20" },
      ],
      tags: [{ kind: "customer", value: "SMB", source_url: source, source_date: "2026-11-20" }],
    },
  ],
  tags: [
    { kind: "customer", value: "SMB" },
    { kind: "does", value: "voice agent" },
  ],
};

describe("Directory", () => {
  afterEach(cleanup);

  it("shows each company's facts, each with its source and date", async () => {
    render(<Directory search={async () => data} />);
    const card = await screen.findByRole("article", { name: "Fernly" });
    const fact = within(card).getByText("AI support agent").closest("li");
    expect(fact).not.toBeNull();
    const facts = within(fact as HTMLElement);
    expect(facts.getByRole("link", { name: "fernly.example" }).getAttribute("href")).toBe(source);
    expect(facts.getByText(/2026-11-20/)).toBeTruthy();
  });

  it("searches with the typed text and the picked tags", async () => {
    const search = vi.fn(async () => data);
    render(<Directory search={search} />);
    await screen.findByRole("article", { name: "Fernly" });

    fireEvent.change(screen.getByLabelText("Search companies"), { target: { value: "voice" } });
    fireEvent.click(screen.getByRole("button", { name: "voice agent" }));

    await waitFor(() => expect(search).toHaveBeenLastCalledWith("voice", ["does:voice agent"]));
    expect(screen.getByRole("button", { name: "voice agent" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("says so when no company matches", async () => {
    render(<Directory search={async () => ({ companies: [], tags: [] })} />);
    expect(await screen.findByText("No company matches.")).toBeTruthy();
  });
});
