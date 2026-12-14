import { describe, expect, it } from "vitest";
import { shown } from "./UnitPrices";

describe("shown", () => {
  it("rounds a price to at most 2 decimals", () => {
    expect(shown("20.4326")).toBe("20.43");
    expect(shown("8.5")).toBe("8.50");
    expect(shown("19")).toBe("19");
    expect(shown("0")).toBe("0");
  });

  it("keeps a price below 0.01 readable instead of 0.00", () => {
    expect(shown("0.000412")).toBe("0.00041");
  });

  it("leaves text that is not a number as it is", () => {
    expect(shown("Free")).toBe("Free");
  });
});
