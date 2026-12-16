import { describe, expect, it } from "vitest";
import type { AgentStepEvent, Claim, ProgressEvent, ProgressStep } from "./api";
import { pipeline } from "./pipeline";

let nextId = 1;
const at = (s: number) => new Date(Date.UTC(2026, 11, 6, 10, 0, s)).toISOString();
const step = (
  competitor: string | null,
  call: number,
  kind: AgentStepEvent["step"],
  caption: string,
  s = 0,
): AgentStepEvent => ({
  id: nextId++,
  claim_id: null,
  tool_call: call,
  step: kind,
  agent: "main",
  caption,
  label: null,
  competitor,
  at: at(s),
});
const AGENT = { found: "main", handed: "evaluator", checking: "evaluator", sentback: "main", labelled: null };
const ev = (
  claim: string,
  competitor: string,
  kind: ProgressStep,
  caption: string = kind,
  label: ProgressEvent["label"] = null,
): ProgressEvent => ({
  id: nextId++,
  claim_id: claim,
  step: kind,
  agent: AGENT[kind] as ProgressEvent["agent"],
  caption,
  label,
  competitor,
  at: at(9),
});
const claim = (id: string, company: string, value_text: string, kind: Claim["kind"] = "price") =>
  ({ id, company, plan: "Starter", kind, value_text, label: null }) as Claim;

const run = (steps: AgentStepEvent[], events: ProgressEvent[] = [], claims: Claim[] = [], done = false) =>
  pipeline({ steps, events, claims, competitors: ["Tidio", "Hay"], done });

describe("pipeline", () => {
  it("shows the main agent's open step before any claim, and each competitor's step", () => {
    const steps = [
      step(null, 1, "tool_start", "Searching the web: support"), // the proposal's step: not the search's
      step(null, 1, "tool_done", "Searching the web: support"),
      step("Tidio", 2, "tool_start", "Opening tidio.com/pricing", 5),
    ];
    let p = run(steps);
    expect(p.main).toEqual({ text: "Opening tidio.com/pricing", busy: true });
    expect(p.evaluator).toEqual({ text: "Waiting for the first fact", busy: false });
    expect(p.competitors.map((c) => [c.name, c.phase, c.current])).toEqual([
      ["Tidio", "finding", true],
      ["Hay", "waiting", false],
    ]);
    expect(p.startedAt).toBe(at(5)); // the search's first step, not the proposal's

    steps.push(
      step("Tidio", 2, "tool_done", "Opening tidio.com/pricing"),
      step("Tidio", 3, "tool_start", "Reading tidio.com/pricing"),
    );
    p = run(steps);
    expect(p.main.text).toBe("Reading tidio.com/pricing");
    expect(p.competitors[0].phase).toBe("reading");
  });

  it("marks every competitor searched at once as live, not only the newest one", () => {
    const steps = [
      step("Tidio", 1, "tool_start", "Reading tidio.com/pricing", 5),
      step("Hay", 2, "tool_start", "Reading hay.chat/pricing", 6),
    ];
    expect(run(steps).competitors.map((c) => [c.name, c.current])).toEqual([
      ["Tidio", true],
      ["Hay", true],
    ]);
  });

  it("moves a fact from the tray to the line, the desk and the table, and counts it", () => {
    const steps = [step("Tidio", 1, "tool_start", "Reading tidio.com/pricing")];
    const claims = [claim("c1", "Tidio", "$29 / month")];
    const events = [ev("c1", "Tidio", "found", "Found a price: $29 / month")];
    let p = run(steps, events, claims);
    expect(p.slips.map((s) => s.place)).toEqual(["tray"]);
    expect(p.main.text).toBe("Found Tidio's plan price: $29 / month");
    expect(p.competitors[0]).toMatchObject({ phase: "reading", found: 1, checked: 0 });

    events.push(ev("c1", "Tidio", "handed"));
    p = run(steps, events, claims);
    expect(p.slips[0].place).toBe("queue");
    expect(p.competitors[0].phase).toBe("checking");
    expect(p.evaluator.busy).toBe(true);

    events.push(ev("c1", "Tidio", "checking"));
    p = run(steps, events, claims);
    expect(p.slips[0].place).toBe("desk");
    expect(p.evaluator.text).toBe("Checking Tidio's plan price against the saved page");

    events.push(ev("c1", "Tidio", "labelled", "Verified", "verified"));
    p = run(steps, events, claims);
    expect(p.slips[0].place).toBe("cell");
    expect(p.rows).toEqual(["price"]);
    expect(p.counts).toEqual({ handed: 1, sentBack: 0, landed: 1, checked: 1 });
    expect(p.evaluator.text).toBe("Labelled Tidio's plan price verified");
    expect(p.competitors[0]).toMatchObject({ checked: 1, phase: "reading" }); // still reading the page
  });

  it("keeps a just-labelled or just-sent-back fact on the desk for a moment", () => {
    const claims = [claim("c1", "Tidio", "$29 / month")];
    const events = [ev("c1", "Tidio", "found"), ev("c1", "Tidio", "handed"), ev("c1", "Tidio", "checking")];
    const back = ev("c1", "Tidio", "sentback", "Sent back: $15 is the yearly price");
    const fresh = (id: number) => id === back.id;
    let p = pipeline({ steps: [], events: [...events, back], claims, competitors: [], done: false, fresh });
    expect(p.slips[0]).toMatchObject({ place: "desk", sentBack: "Sent back: $15 is the yearly price" });
    expect(p.evaluator.text).toBe("Sent Tidio's plan price back: $15 is the yearly price");

    p = pipeline({ steps: [], events: [...events, back], claims, competitors: [], done: false });
    expect(p.slips[0].place).toBe("tray"); // then it glides back to the main agent
    expect(p.main.text).toBe("Fixing Tidio's plan price, sent back");
    expect(p.counts.sentBack).toBe(1);

    const label = ev("c1", "Tidio", "labelled", "Verified", "verified");
    p = pipeline({
      steps: [],
      events: [...events, label],
      claims,
      competitors: [],
      done: false,
      fresh: (id) => id === label.id,
    });
    expect(p.slips[0]).toMatchObject({ place: "desk", stamped: true });
  });

  it("names a fact's competitor from its event before the claim is fetched", () => {
    const p = run([], [ev("c9", "Hay", "found", "Found a price: €50")]);
    expect(p.slips[0]).toMatchObject({ competitor: "Hay", claim: undefined, row: null });
    expect(p.competitors[1]).toMatchObject({ name: "Hay", found: 1 });
  });

  it("marks a competitor done only once its search has ended, not between its pages", () => {
    const claims = [claim("c1", "Tidio", "$29 / month")];
    const events = [ev("c1", "Tidio", "found"), ev("c1", "Tidio", "handed"), ev("c1", "Tidio", "labelled")];
    const steps = [
      step("Tidio", 1, "tool_start", "Opening tidio.com/pricing"),
      step("Tidio", 1, "tool_done", "Opening tidio.com/pricing"),
      step("Tidio", 2, "tool_start", "Reading tidio.com/pricing"),
      step("Tidio", 2, "tool_done", "Reading tidio.com/pricing"),
    ];
    // Its first page is read and its fact checked; the cross-check may still read another page.
    expect(run(steps, events, claims).competitors[0]).toMatchObject({ phase: "checking", started: true });
    const ended = { ...step("Tidio", 0, "competitor_done", "Done"), tool_call: null };
    expect(run([...steps, ended], events, claims).competitors[0]).toMatchObject({
      phase: "done",
      note: null,
    });
  });

  it("says why a competitor was not checked, and a competitor not started has not started", () => {
    const skipped = {
      ...step("Hay", 0, "competitor_done", "Not checked: tool call limit reached"),
      tool_call: null,
    };
    let p = run([skipped]);
    expect(p.competitors[1]).toMatchObject({
      phase: "skipped",
      note: "Not checked: tool call limit reached",
    });
    expect(p.competitors[0]).toMatchObject({ phase: "waiting", started: false });

    const blocked = {
      ...step(
        "Tidio",
        0,
        "competitor_done",
        "Sorry, we couldn't check this product: the site blocked access.",
      ),
      tool_call: null,
    };
    p = run([blocked]);
    expect(p.competitors[0]).toMatchObject({
      phase: "skipped",
      note: "Sorry, we couldn't check this product: the site blocked access.",
    });

    // The run ended (an error) before Tidio's search did.
    p = run([step("Tidio", 1, "tool_start", "Opening tidio.com/pricing")], [], [], true);
    expect(p.competitors.map((c) => [c.phase, c.note])).toEqual([
      ["skipped", "Not checked: the run ended first"],
      ["skipped", "Not checked: the run ended first"],
    ]);
    expect(p.main).toEqual({ text: "Finished", busy: false });
  });

  it("puts a fact under the competitor whose search found it, whatever company the model wrote", () => {
    const p = run([], [ev("c1", "Tidio", "found")], [claim("c1", "Tidio Inc", "$29 / month")]);
    expect(p.slips[0].competitor).toBe("Tidio");
    expect(p.competitors.map((c) => c.name)).toEqual(["Tidio", "Hay"]);
  });
});
