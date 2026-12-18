import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Claim } from "./api";
import { CompetitorPrices, companies, monthlyFigureBilledYearly } from "./CompetitorPrices";
import { unitOf } from "./units";

let n = 0;
const fact = (over: Partial<Claim>): Claim => {
  n += 1;
  return {
    id: `c${n}`,
    company: "Goelo",
    plan: "Starter",
    kind: "price",
    value_text: "19€/ month per workspace",
    amount: "19",
    currency: "€",
    unit: "workspace",
    billing: "monthly",
    quote: "19€/ month per workspace",
    label: "verified",
    reason: "Official pricing page",
    citation: n,
    support_check: null,
    source: {
      id: 1,
      url: "https://www.goelo.com/pricing",
      source_type: "official",
      access_state: "readable",
      read_at: "2026-12-15T07:44:00+00:00",
      has_saved_page: true,
    },
    ...over,
  };
};

describe("unitOf", () => {
  it("reads what a price is charged per, without the time it covers", () => {
    expect(unitOf("per user per month")).toBe("user");
    expect(unitOf("user/month")).toBe("user");
    expect(unitOf("seat")).toBe("seat");
    expect(unitOf("month")).toBeNull();
    expect(unitOf("forever")).toBeNull();
    expect(unitOf(null)).toBeNull();
  });
});

describe("companies", () => {
  it("lists each competitor's plans from free to dearest, a plan with no figure last", () => {
    const [goelo] = companies([
      fact({ plan: "Scale", amount: "99" }),
      fact({ plan: "Custom", amount: null, value_text: "Contact sales", label: "unknown" }),
      fact({ plan: "Free", amount: "0" }),
      fact({ plan: "Starter" }),
    ]);
    expect(goelo.plans.map((p) => p.name)).toEqual(["Free", "Starter", "Scale", "Custom"]);
    expect(goelo.charges).toBe("Per workspace, billed monthly");
  });

  it("keeps a confirmed competitor with no facts, and shows a repeated price once", () => {
    const [goelo, tidio] = companies(
      [fact({ plan: "Free", amount: "0" }), fact({ plan: "Free", amount: "0" })],
      ["Goelo", "Tidio"],
    );
    expect(goelo.plans[0].prices).toHaveLength(1);
    expect(Object.values(goelo.plans[0].same)).toEqual([[expect.any(Number)]]);
    expect(tidio.plans).toEqual([]);
  });

  it("says monthly or yearly when a competitor lists both", () => {
    const [c] = companies([fact({}), fact({ billing: "annual", amount: "15" })]);
    expect(c.charges).toBe("Per workspace, monthly or yearly");
  });
});

describe("monthlyFigureBilledYearly", () => {
  const price = (value_text: string, unit: string | null, billing: Claim["billing"]) => ({
    value_text,
    unit,
    billing,
  });
  it("is a per-month figure on a yearly view", () => {
    expect(monthlyFigureBilledYearly(price("US$18 per month", "month", "annual"))).toBe(true);
    expect(monthlyFigureBilledYearly(price("$33 /mo.", null, "annual"))).toBe(true);
    expect(monthlyFigureBilledYearly(price("$19/mo billed annually", "seat", "annual"))).toBe(true);
  });
  it("is not a yearly total or a monthly price", () => {
    expect(monthlyFigureBilledYearly(price("$216/year", "year", "annual"))).toBe(false);
    expect(monthlyFigureBilledYearly(price("$950 billed yearly", null, "annual"))).toBe(false);
    expect(monthlyFigureBilledYearly(price("US$20 per month", "month", "monthly"))).toBe(false);
  });
  it("is per month when its plan bills monthly at no less: a whole year cannot cost less than one month", () => {
    const yearly = { ...price("$19", "seat", "annual"), amount: "19", currency: "USD" };
    const monthly = { ...price("$29", "seat", "monthly"), amount: "29", currency: "USD" };
    expect(monthlyFigureBilledYearly(yearly, [monthly])).toBe(true);
    expect(monthlyFigureBilledYearly(yearly)).toBe(false);
    // A yearly figure above the monthly one may be a yearly total.
    expect(monthlyFigureBilledYearly({ ...yearly, amount: "290" }, [monthly])).toBe(false);
    // Another currency or unit says nothing about it.
    expect(monthlyFigureBilledYearly(yearly, [{ ...monthly, currency: "EUR" }])).toBe(false);
    expect(monthlyFigureBilledYearly(yearly, [{ ...monthly, unit: "workspace" }])).toBe(false);
  });
});

describe("CompetitorPrices", () => {
  it("says per month on a monthly figure billed yearly, so it never reads as a yearly price", () => {
    const claims = [
      fact({
        value_text: "US$18 per month",
        amount: "18",
        currency: "US$",
        unit: "month",
        billing: "annual",
      }),
    ];
    render(<CompetitorPrices claims={claims} loadSavedPage={async () => ""} />);
    expect(screen.getByText("per month, billed yearly")).toBeTruthy();
  });

  afterEach(cleanup);

  it("says Free with no billing, and shows a sentence saved as a price as a quiet note", () => {
    const sentence = "Prices shown in USD for the US. Pricing may vary by country.";
    render(
      <CompetitorPrices
        claims={[
          fact({ plan: "Basic", amount: "0" }),
          fact({ plan: "", amount: null, value_text: sentence, unit: null, billing: null }),
        ]}
        loadSavedPage={async () => ""}
      />,
    );
    const basic = screen.getByText("Basic").closest("li") as HTMLElement;
    expect(within(basic).getByText("Free")).toBeTruthy();
    expect(within(basic).queryByText(/billed/)).toBeNull();
    const note = screen.getByText(sentence);
    expect(note.tagName).toBe("P");
    expect(note.className).toContain("text-muted-foreground");
    const unnamed = note.closest("li") as HTMLElement;
    expect(within(unnamed).getByText("No price recorded")).toBeTruthy();
  });

  it("never shows words with no price as a per-unit price, like Gorgias's never priced per agent", () => {
    render(
      <CompetitorPrices
        claims={[
          fact({
            company: "Gorgias",
            plan: "Starter",
            amount: null,
            currency: null,
            value_text: "never priced per agent",
            unit: "agent",
            label: "unknown",
          }),
          fact({
            company: "Gorgias",
            plan: "Enterprise",
            amount: null,
            currency: null,
            value_text: "Contact sales",
            unit: "agent",
            billing: null,
            label: "unknown",
          }),
        ]}
        loadSavedPage={async () => ""}
      />,
    );
    expect(screen.queryByText("per agent")).toBeNull(); // no unit shown with words that are no figure
    const starter = screen.getByText("Starter").closest("li") as HTMLElement;
    expect(within(starter).getByText("No price recorded")).toBeTruthy();
    expect(within(starter).getByText("never priced per agent").tagName).toBe("P");
    expect(screen.getByText("Contact sales")).toBeTruthy();
  });

  it("lists up to three things a plan includes, one per line", () => {
    render(
      <CompetitorPrices
        claims={[
          fact({ plan: "Pro" }),
          ...["Unlimited users", "API access", "SSO", "Audit log"].map((value_text) =>
            fact({ plan: "Pro", kind: "included", amount: null, value_text, unit: null, billing: null }),
          ),
        ]}
        loadSavedPage={async () => ""}
      />,
    );
    const pro = screen.getByText("Pro").closest("li") as HTMLElement;
    const items = within(pro).getAllByRole("listitem");
    expect(items.map((i) => i.textContent?.replace(/\d+$/, ""))).toEqual([
      "Unlimited users",
      "API access",
      "SSO",
    ]);
  });

  it("shows a price the founder called not a real conflict with a your call tag, not verified", () => {
    render(
      <CompetitorPrices
        claims={[fact({ plan: "Premium", label: "conflicting", founder_dismissed: true })]}
        loadSavedPage={async () => ""}
      />,
    );
    const premium = screen.getByText("Premium").closest("li") as HTMLElement;
    expect(within(premium).getByText("your call")).toBeTruthy();
    expect(within(premium).queryByText("conflicting")).toBeNull();
    expect(within(premium).queryByText("verified")).toBeNull();
  });

  it("shows a verified price plainly, an unverified one with its label, and opens a source", async () => {
    const claims = [
      fact({ plan: "Starter" }),
      fact({ plan: "Scale", amount: "99", label: "unknown", reason: "Source does not support the claim" }),
      fact({ company: "Tidio", plan: "Free", amount: "0", unit: null, billing: null }),
    ];
    render(<CompetitorPrices claims={claims} loadSavedPage={async () => "Scale 99€/ month per workspace"} />);

    expect(screen.getByText(/2 of 3 prices verified/)).toBeTruthy();
    const goelo = screen.getByRole("region", { name: "Goelo" });
    const starter = within(goelo).getByText("Starter").closest("li") as HTMLElement;
    expect(within(starter).getByText("€19")).toBeTruthy();
    expect(within(starter).queryByText("unknown")).toBeNull();
    const scale = within(goelo).getByText("Scale").closest("li") as HTMLElement;
    expect(within(scale).getByText("unknown")).toBeTruthy();
    expect(within(screen.getByRole("region", { name: "Tidio" })).getAllByText("Free")).toHaveLength(2); // the plan and its price

    fireEvent.click(within(scale).getByRole("button", { name: `Citation ${claims[1].citation}` }));
    const panel = screen.getByRole("dialog", { name: `Citation ${claims[1].citation}` });
    expect(within(panel).getByText("Source does not support the claim")).toBeTruthy();
  });
});
