import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AiInterpretationPanel } from "./AiInterpretationPanel";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const record = {
  lang: "hu", model: "claude-sonnet-5-5", status: "draft", approved_by: null,
  created_at: "", updated_at: "", dropped: [], pages: ["exec", "waterfall"],
  check: { numbers: 3, problems: [] },
  content: {
    titles: { exec: "Évente 0,70 M€ nyerhető vissza" }, notes: { waterfall: "A legtöbb a számla után szivárog el." },
    findings: [{ title: "Retailer D", finding: "Veszteséges.", action: "Újratárgyalni." }],
  },
};

describe("AiInterpretationPanel", () => {
  it("drafts with Claude, shows the editable text and the engine's number check", async () => {
    vi.stubEnv("NEXT_PUBLIC_CRI_API_URL", "http://engine");
    const calls: string[] = [];
    vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push(`${method} ${url.replace("http://engine", "")}`);
      if (method === "GET") return new Response(JSON.stringify({ detail: "nincs" }), { status: 404 });
      if (method === "POST") return new Response(JSON.stringify(record), { status: 201 });
      return new Response(
        JSON.stringify({ detail: "1 szám nem szerepel", problems: [{ where: "notes.waterfall", number: "31337", text: "" }] }),
        { status: 422 },
      );
    });
    render(<AiInterpretationPanel uploadId="up-00002" approver="" />);
    await userEvent.click(await screen.findByRole("button", { name: /AI-tervezet készítése/ }));
    expect(await screen.findByDisplayValue("Évente 0,70 M€ nyerhető vissza")).toBeInTheDocument();
    expect(screen.getByText("AI-tervezet")).toBeInTheDocument();
    expect(screen.getByText(/3 szám ellenőrizve/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Jóváhagyás/ })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Mentés tervezetként" }));
    expect(await screen.findByText(/a\(z\) 31337 nem szerepel/)).toBeInTheDocument();
    expect(calls).toEqual([
      "GET /api/uploads/up-00002/interpretation?lang=hu",
      "POST /api/uploads/up-00002/interpretation?lang=hu",
      "PUT /api/uploads/up-00002/interpretation?lang=hu",
    ]);
  });
});
