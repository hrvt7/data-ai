import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { DataTable } from "./DataTable";

const rows = [
  { id: "a", name: "Alfa", value: 2 },
  { id: "b", name: "Béta", value: 5 },
  { id: "c", name: "Gamma", value: -1 },
];

describe("DataTable", () => {
  it("sorts by a column and toggles direction", async () => {
    render(
      <DataTable rows={rows} rowKey={(r) => r.id} initialSort={{ key: "value", dir: "desc" }}
        columns={[
          { key: "name", header: "Név", render: (r) => r.name },
          { key: "value", header: "Érték", render: (r) => r.value, sortValue: (r) => r.value },
        ]} />,
    );
    const names = () => screen.getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell")[0].textContent);
    expect(names()).toEqual(["Béta", "Alfa", "Gamma"]);
    await userEvent.click(screen.getByRole("button", { name: /Érték/ }));
    expect(names()).toEqual(["Gamma", "Alfa", "Béta"]);
  });
});
