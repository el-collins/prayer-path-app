import { ApiError } from "./accounts.ts";

export type PublishedGuide = {
  id: string;
  title: string;
  description: string | null;
  category_id: string | null;
  approved_point_count: number;
};
export type Programme = {
  id: string;
  name: string;
  total_days: number;
  prayers_per_day: number;
  generation_mode: string;
  topic: string | null;
  distribution_strategy: string;
  plan_version: number;
  batch_size: number;
  guide_snapshots: { id: string; title: string }[];
  content_version: number;
  archived_at: string | null;
  created_at: string;
};
export type ProgrammeDay = {
  id: string;
  day_number: number;
  generation_status: string;
  error_message: string | null;
  completed_at: string | null;
};
export type ProgrammeBatch = {
  id: string;
  start_day: number;
  end_day: number;
  status: string;
  attempt_count: number;
  error_message: string | null;
  ai_usage: Record<string, number> | null;
  created_at: string;
  updated_at: string;
};
export type ProgrammePrayer = {
  id: string;
  position: number;
  text_snapshot: string;
  original_source_text: string;
  source_guide_title: string;
  source_document_title: string;
  source_page: number;
  category_name: string | null;
  scripture_references: string[];
  content_type: string;
  context_source_point_id: string | null;
  ai_provider: string | null;
  ai_model: string | null;
  prompt_version: string | null;
};
export type ProgrammeOverview = {
  programme: Programme;
  days: ProgrammeDay[];
  completed_days: number;
  pending_days: number;
  queued_days: number;
  generating_days: number;
  ready_days: number;
  failed_days: number;
  active_batch: ProgrammeBatch | null;
  can_queue_next: boolean;
};
export type DayDetail = { day: ProgrammeDay; prayers: ProgrammePrayer[] };
export type ProgrammeExport = {
  id: string;
  format: string;
  scope: string;
  selected_days: number[] | null;
  content_version: number;
  status: string;
  error_message: string | null;
  file_size: number | null;
  created_at: string;
};
export type ExportDownload = {
  export: ProgrammeExport;
  download_url: string | null;
  note: string | null;
};
export type ProgrammeSettings = {
  request_id: string;
  name: string;
  total_days: number;
  prayers_per_day: number;
  guide_ids: string[];
  distribution_strategy: "random" | "balanced";
  generation_mode: "original" | "ai_assisted" | "hybrid";
  topic?: string;
};
const record = (data: unknown): data is Record<string, unknown> =>
  typeof data === "object" && data !== null;
const count = (data: unknown): data is number =>
  typeof data === "number" && Number.isInteger(data) && data >= 0;
const strings = (data: unknown): data is string[] =>
  Array.isArray(data) && data.every((item) => typeof item === "string");
const numbers = (data: unknown): data is number[] =>
  Array.isArray(data) && data.every((item) => count(item));
function programme(data: unknown): Programme {
  if (
    !record(data) ||
    typeof data.id !== "string" ||
    typeof data.name !== "string" ||
    !count(data.total_days) ||
    !count(data.prayers_per_day) ||
    !["original", "ai_assisted", "hybrid"].includes(String(data.generation_mode)) ||
    (data.topic !== null && typeof data.topic !== "string") ||
    !["random", "balanced"].includes(String(data.distribution_strategy)) ||
    !count(data.plan_version) ||
    !count(data.batch_size) ||
    !count(data.content_version) ||
    (data.archived_at !== null && typeof data.archived_at !== "string") ||
    typeof data.created_at !== "string" ||
    !Array.isArray(data.guide_snapshots) ||
    !data.guide_snapshots.every(
      (g) =>
        record(g) && typeof g.id === "string" && typeof g.title === "string",
    )
  )
    throw new Error("Unexpected programme response.");
  return data as Programme;
}
function day(data: unknown): ProgrammeDay {
  if (
    !record(data) ||
    typeof data.id !== "string" ||
    !count(data.day_number) ||
    typeof data.generation_status !== "string" ||
    (data.error_message !== null && typeof data.error_message !== "string") ||
    (data.completed_at !== null && typeof data.completed_at !== "string")
  )
    throw new Error("Unexpected day response.");
  return data as ProgrammeDay;
}
function batch(data: unknown): ProgrammeBatch {
  if (
    !record(data) ||
    typeof data.id !== "string" ||
    !count(data.start_day) ||
    !count(data.end_day) ||
    typeof data.status !== "string" ||
    !count(data.attempt_count) ||
    (data.error_message !== null && typeof data.error_message !== "string") ||
    (data.ai_usage !== null && !record(data.ai_usage)) ||
    typeof data.created_at !== "string" ||
    typeof data.updated_at !== "string"
  )
    throw new Error("Unexpected batch response.");
  return data as ProgrammeBatch;
}
function prayer(data: unknown): ProgrammePrayer {
  if (
    !record(data) ||
    typeof data.id !== "string" ||
    !count(data.position) ||
    typeof data.text_snapshot !== "string" ||
    typeof data.original_source_text !== "string" ||
    typeof data.source_guide_title !== "string" ||
    typeof data.source_document_title !== "string" ||
    !count(data.source_page) ||
    !strings(data.scripture_references) ||
    !["original", "ai_generated"].includes(String(data.content_type)) ||
    (data.category_name !== null && typeof data.category_name !== "string") ||
    (data.context_source_point_id !== null &&
      typeof data.context_source_point_id !== "string") ||
    (data.ai_provider !== null && typeof data.ai_provider !== "string") ||
    (data.ai_model !== null && typeof data.ai_model !== "string") ||
    (data.prompt_version !== null && typeof data.prompt_version !== "string")
  )
    throw new Error("Unexpected prayer response.");
  return data as ProgrammePrayer;
}
function exportRecord(data: unknown): ProgrammeExport {
  if (
    !record(data) ||
    typeof data.id !== "string" ||
    !["pdf", "docx"].includes(String(data.format)) ||
    !["full", "selected_days"].includes(String(data.scope)) ||
    (data.selected_days !== null && !numbers(data.selected_days)) ||
    !count(data.content_version) ||
    !["queued", "running", "completed", "failed"].includes(String(data.status)) ||
    (data.error_message !== null && typeof data.error_message !== "string") ||
    (data.file_size !== null && !count(data.file_size)) ||
    typeof data.created_at !== "string"
  )
    throw new Error("Unexpected export response.");
  return data as ProgrammeExport;
}
function exportDownload(data: unknown): ExportDownload {
  if (
    !record(data) ||
    (data.download_url !== null && typeof data.download_url !== "string") ||
    (data.note !== null && typeof data.note !== "string")
  )
    throw new Error("Unexpected export download response.");
  return {
    export: exportRecord(data.export),
    download_url: data.download_url as string | null,
    note: data.note as string | null,
  };
}
export function createProgrammeClient(
  baseUrl: string,
  getToken: () => Promise<string>,
  request: typeof fetch = globalThis.fetch,
) {
  async function call(
    path: string,
    method = "GET",
    body?: unknown,
  ): Promise<unknown> {
    const token = await getToken();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await request(`${baseUrl.replace(/\/+$/, "")}${path}`, {
        method,
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: body === undefined ? undefined : JSON.stringify(body),
        cache: "no-store",
        signal: controller.signal,
      });
      if (!response.ok) {
        let message =
          response.status === 401
            ? "Please sign in again."
            : response.status === 404
              ? "Programme or day not found."
              : "Unable to load or save this programme. Please retry.";
        if ([409, 422].includes(response.status)) {
          const error: unknown = await response.json().catch(() => null);
          message =
            record(error) && typeof error.detail === "string"
              ? error.detail
              : "Check the programme settings and try again.";
        }
        throw new ApiError(response.status, message);
      }
      return response.status === 204 ? undefined : await response.json();
    } catch (error) {
      if (controller.signal.aborted)
        throw new Error(
          "The request timed out. Retry with the same settings to recover your programme.",
        );
      if (error instanceof TypeError)
        throw new Error(
          "Connection unavailable. Check your internet connection and retry.",
        );
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }
  return {
    limits: async () => {
      const data = await call("/programmes/limits");
      if (
        !record(data) ||
        !count(data.max_days) ||
        !count(data.max_prayers_per_day) ||
        !count(data.batch_size) ||
        typeof data.ai_generation_available !== "boolean"
      )
        throw new Error("Unexpected programme limits.");
      return {
        max_days: data.max_days,
        max_prayers_per_day: data.max_prayers_per_day,
        batch_size: data.batch_size,
        ai_generation_available: data.ai_generation_available,
      };
    },
    guides: async (offset = 0): Promise<PublishedGuide[]> => {
      const data = await call(`/guides?offset=${offset}&limit=20`);
      if (
        !Array.isArray(data) ||
        !data.every(
          (g) =>
            record(g) &&
            typeof g.id === "string" &&
            typeof g.title === "string" &&
            (g.description === null || typeof g.description === "string") &&
            (g.category_id === null || typeof g.category_id === "string") &&
            count(g.approved_point_count),
        )
      )
        throw new Error("Unexpected guide list.");
      return data as PublishedGuide[];
    },
    create: async (settings: ProgrammeSettings) =>
      programme(await call("/programmes", "POST", settings)),
    list: async (offset = 0): Promise<Programme[]> => {
      const data = await call(`/programmes?offset=${offset}&limit=20`);
      if (!Array.isArray(data)) throw new Error("Unexpected programme list.");
      return data.map(programme);
    },
    overview: async (id: string): Promise<ProgrammeOverview> => {
      const data = await call(`/programmes/${encodeURIComponent(id)}`);
      if (
        !record(data) ||
        !Array.isArray(data.days) ||
        !count(data.completed_days) ||
        !count(data.pending_days) ||
        !count(data.queued_days) ||
        !count(data.generating_days) ||
        !count(data.ready_days) ||
        !count(data.failed_days) ||
        typeof data.can_queue_next !== "boolean" ||
        (data.active_batch !== null && !record(data.active_batch))
      )
        throw new Error("Unexpected programme overview.");
      return {
        programme: programme(data.programme),
        days: data.days.map(day),
        completed_days: data.completed_days,
        pending_days: data.pending_days,
        queued_days: data.queued_days,
        generating_days: data.generating_days,
        ready_days: data.ready_days,
        failed_days: data.failed_days,
        active_batch: data.active_batch === null ? null : batch(data.active_batch),
        can_queue_next: data.can_queue_next,
      };
    },
    batches: async (id: string): Promise<ProgrammeBatch[]> => {
      const data = await call(`/programmes/${encodeURIComponent(id)}/batches`);
      if (!Array.isArray(data)) throw new Error("Unexpected batch list.");
      return data.map(batch);
    },
    queueNextBatch: async (id: string): Promise<ProgrammeBatch> =>
      batch(await call(`/programmes/${encodeURIComponent(id)}/batches/next`, "POST")),
    retryBatch: async (id: string, batchId: string): Promise<ProgrammeBatch> =>
      batch(
        await call(
          `/programmes/${encodeURIComponent(id)}/batches/${encodeURIComponent(batchId)}/retry`,
          "POST",
        ),
      ),
    day: async (id: string, number: number): Promise<DayDetail> => {
      const data = await call(
        `/programmes/${encodeURIComponent(id)}/days/${number}`,
      );
      if (!record(data) || !Array.isArray(data.prayers))
        throw new Error("Unexpected day content.");
      return { day: day(data.day), prayers: data.prayers.map(prayer) };
    },
    complete: async (id: string, number: number, completed: boolean) =>
      day(
        await call(
          `/programmes/${encodeURIComponent(id)}/days/${number}/completion`,
          "PUT",
          { completed },
        ),
      ),
    setArchived: async (id: string, archived: boolean): Promise<Programme> =>
      programme(
        await call(`/programmes/${encodeURIComponent(id)}/archive`, "PUT", {
          archived,
        }),
      ),
    remove: async (id: string): Promise<void> => {
      await call(`/programmes/${encodeURIComponent(id)}`, "DELETE");
    },
    exports: async (id: string): Promise<ProgrammeExport[]> => {
      const data = await call(`/programmes/${encodeURIComponent(id)}/exports`);
      if (!Array.isArray(data)) throw new Error("Unexpected export list.");
      return data.map(exportRecord);
    },
    createExport: async (
      id: string,
      options: {
        format: "pdf" | "docx";
        scope?: "full" | "selected_days";
        selected_days?: number[];
      },
    ): Promise<ProgrammeExport> =>
      exportRecord(
        await call(`/programmes/${encodeURIComponent(id)}/exports`, "POST", options),
      ),
    retryExport: async (id: string, exportId: string): Promise<ProgrammeExport> =>
      exportRecord(
        await call(
          `/programmes/${encodeURIComponent(id)}/exports/${encodeURIComponent(exportId)}/retry`,
          "POST",
        ),
      ),
    downloadExport: async (id: string, exportId: string): Promise<ExportDownload> =>
      exportDownload(
        await call(
          `/programmes/${encodeURIComponent(id)}/exports/${encodeURIComponent(exportId)}`,
        ),
      ),
  };
}
export type ProgrammeClient = ReturnType<typeof createProgrammeClient>;
