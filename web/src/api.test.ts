import { afterEach, expect, test, vi } from "vitest";
import { askFollowUp, searchMoreCompetitors, startRun } from "./api";

afterEach(() => vi.unstubAllGlobals());

test("a run refused by the daily limit shows the server's reason", async () => {
  const reason = "This demo allows 3 runs per visitor a day, so its free model quotas last for everyone.";
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ detail: reason }), { status: 429 })),
  );
  await expect(startRun("An AI support agent")).rejects.toThrow(reason);
});

test("a follow-up refused by the per-run limit shows the server's reason", async () => {
  const reason = "This demo allows 10 follow-up questions per run, so its free model quotas last.";
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ detail: reason }), { status: 429 })),
  );
  await expect(askFollowUp("run-1", "Which is cheapest?")).rejects.toThrow(reason);
});

test("any other failure to start says so with its status", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("", { status: 500 })),
  );
  await expect(startRun("An AI support agent")).rejects.toThrow("Could not start the run (500).");
});

test("search expansion uses its separate endpoint and returns the updated proposal", async () => {
  const fetch = vi.fn(
    async () => new Response(JSON.stringify({ proposal: { competitors: [], alternatives: [], note: null } })),
  );
  vi.stubGlobal("fetch", fetch);

  await expect(searchMoreCompetitors("run-1")).resolves.toMatchObject({ competitors: [] });
  expect(fetch).toHaveBeenCalledWith("/api/runs/run-1/competitors/search", { method: "POST" });
});
