import { describe, expect, it } from "vitest";
import type { Claim } from "./api";
import { buildMatrix, cellEntries, reasonOf } from "./evidence";

const claim = (over: Partial<Claim>): Claim =>
  ({
    id: "c1",
    company: "Fernly",
    plan: "Pro",
    kind: "price",
    value_text: "$49",
    label: "verified",
    citation: 1,
    ...over,
  }) as Claim;

describe("cellEntries", () => {
  it("puts a chain of outdated values behind the newest claim", () => {
    const entries = cellEntries([
      claim({ id: "old", label: "outdated", replaced_by: "mid" }),
      claim({ id: "mid", label: "outdated", replaced_by: "new" }),
      claim({ id: "new" }),
    ]);
    expect(entries.map((e) => e.claim.id)).toEqual(["new"]);
    expect(entries[0].older.map((c) => c.id)).toEqual(["old", "mid"]);
  });

  it("keeps an outdated value on its own when what replaced it is not in the cell", () => {
    const entries = cellEntries([
      claim({ id: "old", label: "outdated", replaced_by: "gone" }),
      claim({ id: "b" }),
    ]);
    expect(entries.map((e) => e.claim.id)).toEqual(["b", "old"]);
  });
});

describe("reasonOf", () => {
  it("gives the reason only for labels the agent could not settle by a source", () => {
    expect(reasonOf(claim({ label: "unknown", reason: "Contact sales" }))).toBe("Contact sales");
    expect(reasonOf(claim({ label: "outdated", reason: "Archived" }))).toBe("Archived");
    expect(reasonOf(claim({ label: "verified", reason: "Official page" }))).toBeNull();
    expect(reasonOf(claim({ label: "company-claimed", reason: "Own site" }))).toBeNull();
  });
});

describe("buildMatrix", () => {
  it("does not count or keep an outdated value that a newer value in its cell replaced", () => {
    const claims = [claim({ id: "old", label: "outdated", replaced_by: "new" }), claim({ id: "new" })];
    expect(buildMatrix(claims, false).attention).toBe(0);
    expect(buildMatrix(claims, true).rows).toEqual([]);
  });

  it("counts an outdated value that is still its cell's current value", () => {
    const m = buildMatrix([claim({ id: "old", label: "outdated", replaced_by: "elsewhere" })], true);
    expect(m.attention).toBe(1);
    expect(m.rows.map((r) => r.kind)).toEqual(["price"]);
  });

  it("counts the claims that need attention, and not the ones still being checked", () => {
    const m = buildMatrix(
      [claim({}), claim({ id: "c2", label: "unknown" }), claim({ id: "c3", label: null })],
      false,
    );
    expect(m.attention).toBe(1);
  });
});
