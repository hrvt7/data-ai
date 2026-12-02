import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ReportDownloads } from "./ReportDownloads";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("ReportDownloads", () => {
  it("offers the synthetic demo PDFs without the engine", () => {
    render(<ReportDownloads engineConfigured={false} />);
    expect(screen.getByRole("link", { name: /Deutsch/ })).toHaveAttribute("href", "/demo/net-revenue-check-demo_de.pdf");
    expect(screen.getByRole("link", { name: /Magyar/ })).toHaveAttribute("href", "/demo/net-revenue-check-demo_hu.pdf");
    expect(screen.getByText("Szintetikus demó")).toBeInTheDocument();
  });

  it("links the engine report of a ready upload, draft until an approver is named", async () => {
    vi.stubEnv("NEXT_PUBLIC_CRI_API_URL", "http://engine");
    vi.stubGlobal("fetch", async () =>
      new Response(
        JSON.stringify([
          { upload_id: "up-00003", status: "quality_failed", client_name: "Arany Kft.", label: "hibás" },
          { upload_id: "up-00002", status: "ready", client_name: "Arany Kft.", label: "2026 Q3" },
        ]),
        { status: 200 },
      ),
    );
    render(<ReportDownloads engineConfigured />);
    const de = await screen.findByRole("link", { name: /Deutsch/ });
    expect(de).toHaveAttribute("href", "http://engine/api/uploads/up-00002/report?lang=de");
    expect(screen.getByText("Tervezet")).toBeInTheDocument();
    await userEvent.type(screen.getByPlaceholderText("üresen: tervezet"), "Fruzsina");
    expect(screen.getByRole("link", { name: /Magyar/ })).toHaveAttribute(
      "href",
      "http://engine/api/uploads/up-00002/report?lang=hu&approved_by=Fruzsina",
    );
    expect(screen.getByText("Jóváhagyott: Fruzsina")).toBeInTheDocument();
  });
});
