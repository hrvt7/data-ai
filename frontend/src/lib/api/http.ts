/**
 * API data source: the Python engine's HTTP API (`uv run --group api cri serve`).
 * Selected when `NEXT_PUBLIC_CRI_API_URL` is set. The engine runs next to the data
 * (locally), so this mode is for a locally running frontend, not the Vercel demo.
 */
import type {
  ActivityEvent,
  Interpretation,
  InterpretationContent,
  ReportLang,
  Client,
  Dataset,
  InspectResult,
  MappingSpec,
  DatasetMeta,
  QualityReport,
  UploadDetail,
  UploadTemplate,
} from "@/types/cri";

import { EMPTY_DATASET, cubeMethods } from "./cube";
import type { DataSource } from "./source";

export class EngineError extends Error {
  constructor(
    message: string,
    readonly status: number | null,
    readonly data: unknown = null,
  ) {
    super(message);
    this.name = "EngineError";
  }
}

export function engineClient(baseUrl: string) {
  const base = baseUrl.replace(/\/+$/, "");

  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    let response: Response;
    try {
      response = await fetch(`${base}${path}`, { cache: "no-store", ...init });
    } catch {
      throw new EngineError(`A Python-motor nem érhető el (${base}). Fut a „cri serve”?`, null);
    }
    if (!response.ok) {
      let detail = response.statusText;
      let data: unknown = null;
      try {
        data = await response.json();
        detail = (data as { detail?: string }).detail ?? detail;
      } catch {
        /* keep statusText */
      }
      throw new EngineError(detail, response.status, data);
    }
    return (await response.json()) as T;
  }

  return {
    base,
    health: () => request<{ status: string; version: string }>("/api/health"),
    template: () => request<UploadTemplate>("/api/template"),
    clients: () => request<Client[]>("/api/clients"),
    createClient: (body: { name: string; country?: string; note?: string }) =>
      request<Client>("/api/clients", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }),
    uploads: (clientId?: string) =>
      request<UploadDetail[]>(`/api/uploads${clientId ? `?client_id=${encodeURIComponent(clientId)}` : ""}`),
    inspect: (files: File[], clientId?: string) => {
      const form = new FormData();
      for (const f of files) form.append("files", f, f.name);
      return request<InspectResult>(`/api/inspect${clientId ? `?client_id=${encodeURIComponent(clientId)}` : ""}`, { method: "POST", body: form });
    },
    upload: (clientId: string, files: File[], label?: string, mapping?: MappingSpec | null) => {
      const form = new FormData();
      for (const f of files) form.append("files", f, f.name);
      if (label) form.append("label", label);
      if (mapping) form.append("mapping", JSON.stringify(mapping));
      return request<UploadDetail>(`/api/clients/${encodeURIComponent(clientId)}/uploads`, { method: "POST", body: form });
    },
    process: (uploadId: string) => request<UploadDetail>(`/api/uploads/${encodeURIComponent(uploadId)}/process`, { method: "POST" }),
    events: (uploadId: string) => request<ActivityEvent[]>(`/api/uploads/${encodeURIComponent(uploadId)}/events`),
    quality: (uploadId: string) => request<QualityReport>(`/api/uploads/${encodeURIComponent(uploadId)}/quality`),
    dataset: (uploadId: string) =>
      request<Dataset & { upload: UploadDetail; code_version: string }>(`/api/uploads/${encodeURIComponent(uploadId)}/dataset`),
    current: () => request<{ upload: UploadDetail | null }>("/api/current"),
    interpretation: async (uploadId: string, lang: ReportLang): Promise<Interpretation | null> => {
      try {
        return await request<Interpretation>(`/api/uploads/${encodeURIComponent(uploadId)}/interpretation?lang=${lang}`);
      } catch (e) {
        if (e instanceof EngineError && e.status === 404) return null;
        throw e;
      }
    },
    draftInterpretation: (uploadId: string, lang: ReportLang) =>
      request<Interpretation>(`/api/uploads/${encodeURIComponent(uploadId)}/interpretation?lang=${lang}`, { method: "POST" }),
    saveInterpretation: (uploadId: string, lang: ReportLang, content: InterpretationContent, approvedBy?: string) =>
      request<Interpretation>(`/api/uploads/${encodeURIComponent(uploadId)}/interpretation?lang=${lang}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content, approved_by: approvedBy?.trim() || null }),
      }),
    /** Download URL of the Commercial Pulse PDF of one month (default: the newest). */
    pulseUrl: (uploadId: string, lang: ReportLang, month?: string, approvedBy?: string) => {
      const params = new URLSearchParams({ lang });
      if (month) params.set("month", month);
      if (approvedBy?.trim()) params.set("approved_by", approvedBy.trim());
      return `${base}/api/uploads/${encodeURIComponent(uploadId)}/pulse?${params}`;
    },
    /** Download URL of the Net Revenue Check PDF; a draft unless an approver is named. */
    reportUrl: (uploadId: string, lang: "de" | "hu", approvedBy?: string, kind: "premium" | "detail" = "premium") => {
      const params = new URLSearchParams({ lang, kind });
      if (approvedBy?.trim()) params.set("approved_by", approvedBy.trim());
      return `${base}/api/uploads/${encodeURIComponent(uploadId)}/report?${params}`;
    },
  };
}

export type EngineClient = ReturnType<typeof engineClient>;

export const UPLOAD_COOKIE = "cri_upload";

/** The upload picked on the Clients page, read from the cookie on server and client. */
async function selectedUploadId(): Promise<string | null> {
  if (typeof document !== "undefined") {
    const hit = document.cookie.split("; ").find((c) => c.startsWith(`${UPLOAD_COOKIE}=`));
    return hit ? decodeURIComponent(hit.split("=")[1]) : null;
  }
  try {
    const { cookies } = await import("next/headers");
    return (await cookies()).get(UPLOAD_COOKIE)?.value ?? null;
  } catch {
    return null; // outside a request (build, tests)
  }
}

/** Remember which audit to show (client side). */
export function selectUpload(uploadId: string): void {
  document.cookie = `${UPLOAD_COOKIE}=${encodeURIComponent(uploadId)}; path=/; max-age=31536000; samesite=lax`;
}

export function httpSource(baseUrl: string): DataSource {
  const api = engineClient(baseUrl);
  // One dataset per source instance; a new page load gets fresh data.
  let datasetPromise: Promise<(Dataset & { code_version?: string }) | null> | null = null;
  // The audit on screen: the one chosen on the Clients page (cookie), else the newest ready one.
  const current = async () => {
    const chosen = await selectedUploadId();
    if (chosen) {
      const picked = (await api.uploads()).find((u) => u.upload_id === chosen && u.status === "ready");
      if (picked) return picked;
    }
    return (await api.current()).upload;
  };
  const loadFull = () => {
    datasetPromise ??= current().then((u) => (u ? api.dataset(u.upload_id) : null));
    return datasetPromise;
  };
  const load = async () => (await loadFull()) ?? EMPTY_DATASET;

  return {
    kind: "api",
    ...cubeMethods(load),
    async meta(): Promise<DatasetMeta> {
      const [uploads, data, health] = await Promise.all([api.uploads(), loadFull(), api.health()]);
      const cur = await current();
      return {
        synthetic: false,
        disclaimer: "",
        source: `CRI API (${api.base})`,
        seed: null,
        generated_at: cur?.processed_at ?? null,
        code_version: health.version,
        currency: "EUR",
        period: data?.period ?? null,
        company: cur?.client_name ?? "Nincs feldolgozott adat",
        uploads,
        current_upload_id: cur?.upload_id ?? null,
      };
    },
    async leakage() {
      return []; // no detection in the engine yet; never invented
    },
    async quality(uploadId?: string) {
      if (uploadId) return api.quality(uploadId);
      const processed = (await api.uploads()).find((u) => u.status === "ready" || u.status === "quality_failed");
      return processed ? api.quality(processed.upload_id) : null;
    },
    async activity() {
      const uploads = (await api.uploads()).slice(0, 3);
      return (await Promise.all(uploads.map((u) => api.events(u.upload_id)))).flat();
    },
    async template() {
      return api.template();
    },
  };
}
