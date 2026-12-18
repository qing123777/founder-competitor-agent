import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AtAGlance, labelRows } from "./AtAGlance";
import type { Claim, UnitPriceGroup } from "./api";
import { sharedUnits } from "./units";

afterEach(cleanup);

let n = 0;
const fact = (over: Partial<Claim>): Claim => {
  n += 1;
  return {
    id: `c${n}`,
    company: "Fellow",
    plan: "Team",
    kind: "price",
    value_text: "$11",
    amount: "11",
    currency: "$",
    unit: "user",
    billing: "monthly",
    quote: "$11 per user",
    label: "verified",
    reason: "Official pricing page",
    citation: n,
    support_check: null,
    source: {
      id: 1,
      url: "https://fellow.ai/pricing",
      source_type: "official",
      access_state: "readable",
      read_at: "2026-12-16T07:44:00+00:00",
      has_saved_page: true,
    },
    ...over,
  };
};

const claims = [
  fact({ plan: "Free", value_text: "Free", amount: "0" }),
  fact({ plan: "Team", value_text: "$11", amount: "11" }),
  fact({ plan: "Business", value_text: "$23", amount: "23" }),
  fact({ plan: "Enterprise", value_text: "Contact sales", amount: null }),
  fact({ company: "Otter.ai", plan: "Pro", value_text: "$16.99", amount: "16.99" }),
  fact({ company: "Otter.ai", plan: "Business", value_text: "$24", amount: "24" }),
];
const unit = (company: string, plan: string, low: string) => ({
  company,
  plan,
  currency: "USD",
  low,
  high: low,
  working: null,
  claim_ids: [],
  citations: [],
  unknown: null,
});
const groups: UnitPriceGroup[] = [
  {
    unit: "user",
    prices: [
      unit("Fellow", "Team", "11"),
      unit("Fellow", "Business", "23"),
      unit("Otter.ai", "Pro", "16.99"),
      unit("Otter.ai", "Business", "24"),
    ],
  },
];

const view = () => {
  const shared = sharedUnits(groups);
  return render(
    <AtAGlance
      claims={claims}
      competitors={["Fellow", "Otter.ai"]}
      groups={shared.groups}
      loadSavedPage={async () => ""}
    />,
  );
};

describe("AtAGlance", () => {
  it("leads with the shared unit's range, its lowest plan, and who offers a free plan", () => {
    view();
    const section = screen.getByRole("region", { name: "At a glance" });
    expect(within(section).getByText("11 USD – 24 USD")).toBeTruthy();
    expect(within(section).getByText("Lowest per user: Fellow, Team")).toBeTruthy();
    expect(within(section).getByText("1 of 2")).toBeTruthy();
    expect(within(section).getByText("offer a free plan: Fellow")).toBeTruthy();
    expect(within(section).getByText(/does not suggest your price/)).toBeTruthy();
  });

  it("sets each competitor's plans side by side by their place in its own price list", () => {
    view();
    const table = screen.getByRole("table");
    const row = (name: string) => within(table).getByRole("rowheader", { name }).closest("tr") as HTMLElement;
    expect(within(row("Free plan")).getAllByText("Free")).toHaveLength(1); // "Free" over "Free" says it once
    expect(within(row("Free plan")).getByText("none listed")).toBeTruthy();
    expect(within(row("Cheapest paid plan")).getByText("$11")).toBeTruthy();
    expect(within(row("Cheapest paid plan")).getByText("$16.99")).toBeTruthy();
    expect(within(row("Top listed plan")).getByText("$23")).toBeTruthy();
    expect(within(row("Top listed plan")).getByText("$24")).toBeTruthy();
    expect(within(row("Custom / contact sales")).getByText("Contact sales")).toBeTruthy();
  });

  it("copies the table as tab-separated text, for a spreadsheet", async () => {
    const writeText = vi.fn(async (_text: string) => {});
    Object.assign(navigator, { clipboard: { writeText } });
    view();
    fireEvent.click(screen.getByRole("button", { name: "Copy table" }));
    await screen.findByText(/Copied/);
    const text = writeText.mock.calls[0][0] as string;
    expect(text.split("\n")[0]).toBe("\tFellow\tOtter.ai");
    expect(text).toContain("Cheapest paid plan\tTeam: $11 monthly\tPro: $16.99 monthly");
  });

  it("opens a price's source from its citation number", async () => {
    view();
    fireEvent.click(within(screen.getByRole("table")).getAllByRole("button", { name: "Citation 2" })[0]);
    expect(await screen.findByRole("dialog")).toBeTruthy();
  });

  it("with no shared unit, says where paid prices start and with what unit, not a range", () => {
    render(
      <AtAGlance
        claims={claims}
        competitors={["Fellow", "Otter.ai"]}
        groups={[]}
        loadSavedPage={async () => ""}
      />,
    );
    const section = screen.getByRole("region", { name: "At a glance" });
    expect(within(section).getByText("From $11")).toBeTruthy();
    expect(
      within(section).getByText(/Lowest paid price listed: Fellow Team, per user, monthly\. .*not ranked/),
    ).toBeTruthy();
    expect(
      within(section).getByText(/paid prices found across 2 competitors/).previousSibling?.textContent,
    ).toBe("4");
  });

  it("keeps a cell to one monthly and one yearly price, and counts the rest", () => {
    const many = [
      fact({ company: "Otter.ai", plan: "Pro", value_text: "$8.49", amount: "8.49" }),
      fact({ company: "Otter.ai", plan: "Pro", value_text: "$16.99", amount: "16.99" }),
      fact({ company: "Otter.ai", plan: "Pro", value_text: "$8.33", amount: "8.33", billing: "annual" }),
    ];
    render(<AtAGlance claims={many} groups={[]} loadSavedPage={async () => ""} />);
    const cell = within(screen.getByRole("table")).getByText("+1 more in the list below");
    expect(cell).toBeTruthy();
  });

  it("leaves add-on prices out of the figures and the table, like Chatbase's extra agents", () => {
    // Chatbase-like: plans billed yearly, plus add-ons with no plan name or named as extras.
    const chatbase = [
      fact({ company: "Chatbase", plan: "Free", value_text: "Free", amount: "0", unit: null }),
      fact({
        company: "Chatbase",
        plan: "Hobby",
        value_text: "$32",
        amount: "32",
        unit: null,
        billing: "annual",
      }),
      fact({
        company: "Chatbase",
        plan: "Business",
        value_text: "$400",
        amount: "400",
        unit: null,
        billing: "annual",
      }),
      fact({
        company: "Chatbase",
        id: "addon1",
        plan: "",
        value_text: "$25 per extra agent",
        amount: "25",
        unit: "agent",
      }),
      fact({
        company: "Chatbase",
        id: "addon2",
        plan: "Extra message credits",
        value_text: "$12",
        amount: "12",
        unit: "1000 credits",
      }),
      fact({
        company: "Botpress",
        plan: "Team",
        value_text: "never priced per agent",
        amount: null,
        currency: null,
        unit: "agent",
        label: "unknown",
      }),
      fact({
        company: "Botpress",
        plan: "Plus",
        value_text: "$150",
        amount: "150",
        unit: null,
        billing: "annual",
      }),
      fact({
        company: "Botpress",
        plan: "Add-on: extra seat",
        value_text: "$25",
        amount: "25",
        unit: "seat",
      }),
    ];
    const addOnUnits: UnitPriceGroup[] = [
      {
        unit: "agent",
        prices: [
          { ...unit("Chatbase", "", "25"), claim_ids: ["addon1"] },
          unit("Botpress", "Add-on: extra seat", "25"),
        ],
      },
    ];
    const shared = sharedUnits(addOnUnits);
    render(
      <AtAGlance
        claims={chatbase}
        competitors={["Chatbase", "Botpress"]}
        groups={shared.groups}
        loadSavedPage={async () => ""}
      />,
    );
    const section = screen.getByRole("region", { name: "At a glance" });
    expect(within(section).queryByText(/25 USD/)).toBeNull(); // no shared range made of add-ons
    expect(within(section).getByText("From $32")).toBeTruthy();
    expect(
      within(section).getByText(/paid prices found across 2 competitors/).previousSibling?.textContent,
    ).toBe("3");
    const table = screen.getByRole("table");
    expect(within(table).queryByText("never priced per agent")).toBeNull(); // words, not a custom price
    expect(within(table).queryByText("$25")).toBeNull();
    expect(within(table).queryByText("$12")).toBeNull();
    const row = within(table)
      .getByRole("rowheader", { name: "Cheapest paid plan" })
      .closest("tr") as HTMLElement;
    expect(within(row).getByText("$32")).toBeTruthy();
  });

  // Run of 2026-12-18: Gorgias breaks each plan's price into parts, Mercera adds a price per resolution.
  it("leads with a plan's whole price, not a part of it or its price per unit", () => {
    const gorgias = (id: string, plan: string, amount: string, quote: string) =>
      fact({ company: "Gorgias", id, plan, value_text: `$${amount}/mo`, amount, unit: "month", quote });
    const mercera = (id: string, plan: string, amount: string, unitName: string) =>
      fact({ company: "Mercera", id, plan, value_text: `$${amount}`, amount, unit: unitName });
    const run = [
      gorgias("g40", "Starter", "40", "$40/mo"),
      gorgias("g10", "Starter", "10", "Helpdeski$10/mo"),
      gorgias("g30", "Starter", "30", "AI Agenti$30/mo"),
      gorgias("g90", "Basic", "90", "$90/mo"),
      mercera("m290", "Starter", "290", "month"),
      mercera("m097", "Starter", "0.97", "resolution"),
      mercera("m1990", "Scale", "1990", "month"),
      mercera("m066", "Scale", "0.66", "resolution"),
    ];
    const months: UnitPriceGroup[] = [
      {
        unit: "month",
        prices: run
          .filter((c) => c.unit === "month")
          .map((c) => ({ ...unit(c.company, c.plan, c.amount as string), claim_ids: [c.id] })),
      },
    ];
    render(
      <AtAGlance
        claims={run}
        competitors={["Gorgias", "Mercera"]}
        groups={months}
        loadSavedPage={async () => ""}
      />,
    );
    const section = screen.getByRole("region", { name: "At a glance" });
    expect(within(section).getByText("40 USD – 1990 USD")).toBeTruthy();
    expect(within(section).getByText("Lowest per month: Gorgias, Starter")).toBeTruthy();
    const row = within(screen.getByRole("table"))
      .getByRole("rowheader", { name: "Cheapest paid plan" })
      .closest("tr") as HTMLElement;
    expect(within(row).getByText("$40")).toBeTruthy();
    expect(within(row).getByText("$290")).toBeTruthy();
    expect(within(row).getByText("+1 more in the list below")).toBeTruthy(); // $0.97 per resolution
  });

  it("shows a plan's verified price before a cheaper one that is not", () => {
    render(
      <AtAGlance
        claims={[
          fact({ plan: "Advanced", value_text: "$900", amount: "900", unit: "month", label: "unknown" }),
          fact({ plan: "Advanced", value_text: "$1430", amount: "1430", unit: "month" }),
        ]}
        groups={[]}
        loadSavedPage={async () => ""}
      />,
    );
    const table = screen.getByRole("table");
    expect(within(table).getByText("$1430")).toBeTruthy();
    expect(within(table).queryByText("$900")).toBeNull();
  });

  it("keeps a plan's volume tiers, even when two of them add up to a third", () => {
    const tier = (amount: string, contacts: string) =>
      fact({
        plan: "Pro",
        value_text: `$${amount}`,
        amount,
        unit: null,
        quote: `${contacts} contacts $${amount}/mo`,
      });
    render(
      <AtAGlance
        claims={[tier("10", "1,000"), tier("20", "2,000"), tier("30", "3,000")]}
        groups={[]}
        loadSavedPage={async () => ""}
      />,
    );
    expect(screen.getByText("From $10")).toBeTruthy();
  });

  it("puts labels of neighbouring plans in different rows", () => {
    expect(labelRows([4, 5, 6, 60], [16, 16, 16, 16])).toEqual([0, 1, 2, 0]);
  });
});
