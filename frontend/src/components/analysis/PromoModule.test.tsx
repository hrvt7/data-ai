import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import promo from "@/data/demo/promo.json";
import type { PromoEvaluation } from "@/types/cri";

import { PromoModule } from "./PromoModule";

const data = promo as PromoEvaluation;

describe("PromoModule", () => {
  it("shows engine results and filters promotions by verdict", async () => {
    render(<PromoModule data={data} customerNames={{ C01: "Retailer A" }} productNames={{}} />);
    const count = (text: RegExp) => screen.getByText(text).textContent;
    // Display only: 4-digit counts are grouped ("1 000"); the value is unchanged.
    expect(count(/\/ 1\s?000 akció/)).toMatch(/1\s?000 \/ 1\s?000/);
    const verdict = screen.getAllByRole("combobox").at(-1)!;
    await userEvent.selectOptions(verdict, "yes");
    const paid = data.promotions.filter((p) => p.paid_off).length;
    expect(count(/\/ 1\s?000 akció/)).toContain(`${paid}`);
    const table = screen.getAllByRole("table").at(-1)!;
    expect(within(table).queryByText("Veszteséges")).toBeNull();
  });

  it("summaries come straight from the engine export", () => {
    const totals = data.by_mechanic.reduce((s, m) => s + m.promo_count, 0);
    expect(totals).toBe(data.promotions.length);
    const paidOff = data.by_mechanic.reduce((s, m) => s + m.paid_off_count, 0);
    expect(paidOff).toBe(data.promotions.filter((p) => p.paid_off).length);
  });
});
