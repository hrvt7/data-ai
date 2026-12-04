import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProcessPanel } from "./ProcessPanel";

const refresh = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, push }) }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("ProcessPanel", () => {
  it("is disabled and says so without the engine", () => {
    render(<ProcessPanel files={[]} errors={0} missing={[]} engineConfigured={false} />);
    expect(screen.getByText(/nem érhető el/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Feldolgozás indítása" })).toBeDisabled();
  });

  it("uploads, runs the engine and reports the real result", async () => {
    vi.stubEnv("NEXT_PUBLIC_CRI_API_URL", "http://engine");
    const calls: string[] = [];
    vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
      const path = `${init?.method ?? "GET"} ${url.replace("http://engine", "")}`;
      calls.push(path);
      const body =
        path === "GET /api/clients"
          ? [{ client_id: "cl-00001", name: "Arany Kft." }]
          : path.startsWith("POST /api/inspect")
            ? { template: true, sources: [], suggestion: { version: 1, tables: {} }, from_saved: false, problems: [], targets: {}, date_formats: ["iso"] }
          : path === "POST /api/clients/cl-00001/uploads"
            ? { upload_id: "up-00002", status: "uploaded" }
            : { upload_id: "up-00002", status: "quality_failed", message: "2 adatminőségi hiba" };
      return new Response(JSON.stringify(body), { status: 200 });
    });
    const file = new File(["a"], "fact_sell_in.csv");
    render(<ProcessPanel files={[file]} errors={0} missing={[]} engineConfigured />);
    await waitFor(() => expect(screen.getByRole("combobox")).toHaveValue("cl-00001"));
    await waitFor(() => expect(screen.getByRole("button", { name: "Feltöltés és feldolgozás" })).toBeEnabled());
    await userEvent.click(screen.getByRole("button", { name: "Feltöltés és feldolgozás" }));
    await screen.findByText(/2 adatminőségi hiba/, undefined, { timeout: 3000 }); // the tile stays up ≥ 1.4 s
    expect(calls.filter((c) => !c.startsWith("POST /api/inspect"))).toEqual([
      "GET /api/clients",
      "POST /api/clients/cl-00001/uploads",
      "POST /api/uploads/up-00002/process",
    ]);
    expect(screen.getByRole("link", { name: /Hibalista/ })).toHaveAttribute("href", "/quality?upload=up-00002");
    expect(refresh).toHaveBeenCalled();
    // the result opens by itself: here the list of data errors
    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/quality?upload=up-00002"), { timeout: 3000 });
  });

  it("blocks processing while required tables are missing", () => {
    vi.stubEnv("NEXT_PUBLIC_CRI_API_URL", "http://engine");
    vi.stubGlobal("fetch", async (url: string) =>
      new Response(url.includes("/api/inspect")
        ? JSON.stringify({ template: true, sources: [], suggestion: { version: 1, tables: {} }, from_saved: false, problems: [], targets: {}, date_formats: ["iso"] })
        : "[]"));
    render(<ProcessPanel files={[new File(["a"], "x.csv")]} errors={0} missing={["fact_cogs"]} engineConfigured />);
    expect(screen.getByRole("button", { name: "Feltöltés és feldolgozás" })).toBeDisabled();
  });
});

describe("ProcessPanel with a client format", () => {
  it("shows the mapping editor and blocks until required tables have a source", async () => {
    vi.stubEnv("NEXT_PUBLIC_CRI_API_URL", "http://engine");
    const inspect = {
      template: false,
      sources: [{ source_id: "Umsatz.csv", file_name: "Umsatz.csv", headers: ["Belegdatum", "Menge"], row_count: 2, sample: [], distinct: {} }],
      suggestion: { version: 1, tables: { fact_sell_in: { source: "Umsatz.csv", columns: { invoice_date: { from: "Belegdatum" } }, date_format: "dmy_dot", decimal: "," } } },
      from_saved: false,
      problems: [],
      targets: {
        fact_sell_in: { required: true, columns: [{ name: "invoice_date", type: "DATE", required: true, codes: [] }, { name: "quantity_units", type: "INTEGER", required: true, codes: [] }] },
        dim_product: { required: true, columns: [{ name: "sku_id", type: "VARCHAR", required: true, codes: [] }] },
      },
      date_formats: ["iso", "dmy_dot"],
    };
    vi.stubGlobal("fetch", async (url: string) =>
      new Response(JSON.stringify(url.includes("/api/inspect") ? inspect : [{ client_id: "cl-00001", name: "X" }])));
    render(<ProcessPanel files={[new File(["a"], "Umsatz.csv")]} errors={1} missing={[]} engineConfigured />);
    await screen.findByText("Ügyfélformátum → CRI-sablon");
    expect(screen.getByText("Kötelező tábla: válassz forrást.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Feltöltés és feldolgozás" })).toBeDisabled();
  });
});
