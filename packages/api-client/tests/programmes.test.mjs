import test from "node:test";
import assert from "node:assert/strict";
import { createProgrammeClient } from "../src/programmes.ts";

const programme = {
  id: "programme-a",
  name: "Prayer",
  total_days: 2,
  prayers_per_day: 3,
  generation_mode: "original",
  topic: null,
  distribution_strategy: "balanced",
  plan_version: 1,
  batch_size: 5,
  guide_snapshots: [{ id: "guide-a", title: "Guide" }],
  content_version: 1,
  archived_at: null,
  created_at: "2026-12-10T00:00:00Z",
};
const batch = {
  id: "batch-a",
  start_day: 1,
  end_day: 2,
  status: "queued",
  attempt_count: 0,
  error_message: null,
  ai_usage: null,
  created_at: "2026-12-10T00:00:00Z",
  updated_at: "2026-12-10T00:00:00Z",
};

test("programme creation retries preserve request identity and obtain fresh tokens", async () => {
  const requests = [];
  let tokens = 0;
  const api = createProgrammeClient(
    "https://api.example/api/v1/",
    async () => `token-${++tokens}`,
    async (url, init) => {
      requests.push({ url, init });
      return Response.json(programme);
    },
  );
  const settings = {
    request_id: "stable-request-123",
    name: "Prayer",
    total_days: 2,
    prayers_per_day: 3,
    guide_ids: ["guide-a"],
    distribution_strategy: "balanced",
    generation_mode: "original",
  };
  assert.equal((await api.create(settings)).id, "programme-a");
  await api.create(settings);
  assert.equal(requests[0].url, "https://api.example/api/v1/programmes");
  assert.equal(requests[0].init.cache, "no-store");
  assert.equal(requests[0].init.body, requests[1].init.body);
  assert.equal(requests[1].init.headers.Authorization, "Bearer token-2");
});

test("create sends an AI-assisted mode and topic unchanged", async () => {
  let sent;
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async (_, init) => {
      sent = init;
      return Response.json({
        ...programme,
        generation_mode: "ai_assisted",
        topic: "Healing",
      });
    },
  );
  const result = await api.create({
    request_id: "stable-request-123",
    name: "Prayer",
    total_days: 2,
    prayers_per_day: 3,
    guide_ids: ["guide-a"],
    distribution_strategy: "balanced",
    generation_mode: "ai_assisted",
    topic: "Healing",
  });
  assert.equal(JSON.parse(sent.body).topic, "Healing");
  assert.equal(result.generation_mode, "ai_assisted");
  assert.equal(result.topic, "Healing");
});

test("limits reports whether AI generation is configured", async () => {
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async () =>
      Response.json({
        max_days: 30,
        max_prayers_per_day: 10,
        batch_size: 5,
        ai_generation_available: true,
      }),
  );
  assert.deepEqual(await api.limits(), {
    max_days: 30,
    max_prayers_per_day: 10,
    batch_size: 5,
    ai_generation_available: true,
  });
});

test("day validates AI-generated prayers with provenance and no source point", async () => {
  const day = {
    id: "day-a",
    day_number: 1,
    generation_status: "ready",
    error_message: null,
    completed_at: null,
  };
  const aiPrayer = {
    id: "prayer-a",
    position: 1,
    text_snapshot: "A fresh, AI-written prayer point.",
    original_source_text: "Context source text.",
    source_guide_title: "Guide",
    source_document_title: "Document",
    source_page: 1,
    category_name: null,
    scripture_references: [],
    content_type: "ai_generated",
    context_source_point_id: "source-point-a",
    ai_provider: "ollama",
    ai_model: "qwen2.5:3b",
    prompt_version: "prayer-generation-v1",
  };
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async () => Response.json({ day, prayers: [aiPrayer] }),
  );
  const result = await api.day("programme-a", 1);
  assert.equal(result.prayers[0].content_type, "ai_generated");
  assert.equal(result.prayers[0].ai_model, "qwen2.5:3b");
});

test("source shortages are actionable while server faults remain private", async () => {
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async () =>
      Response.json(
        { detail: "Choose more guides or reduce days." },
        { status: 422 },
      ),
  );
  await assert.rejects(api.create({}), /Choose more guides/);
  const unavailable = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async () =>
      Response.json({ detail: "private database error" }, { status: 503 }),
  );
  await assert.rejects(
    unavailable.list(),
    (error) => error.status === 503 && !error.message.includes("private"),
  );
});

test("day validation rejects unexpected content and completion uses explicit boolean", async () => {
  const day = {
    id: "day-a",
    day_number: 1,
    generation_status: "ready",
    error_message: null,
    completed_at: null,
  };
  const invalid = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async () =>
      Response.json({
        day,
        prayers: [{ text_snapshot: "missing source attribution" }],
      }),
  );
  await assert.rejects(invalid.day("programme-a", 1), /Unexpected prayer/);
  let sent;
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async (_, init) => {
      sent = init;
      return Response.json(day);
    },
  );
  await api.complete("programme-a", 1, false);
  assert.equal(sent.method, "PUT");
  assert.deepEqual(JSON.parse(sent.body), { completed: false });
});

test("overview reports batch progress and next/retry batch actions post without a body", async () => {
  const day = {
    id: "day-a",
    day_number: 1,
    generation_status: "ready",
    error_message: null,
    completed_at: null,
  };
  const overviewBody = {
    programme,
    days: [day],
    completed_days: 0,
    pending_days: 0,
    queued_days: 1,
    generating_days: 0,
    ready_days: 1,
    failed_days: 0,
    active_batch: batch,
    can_queue_next: false,
  };
  let lastRequest;
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async (url, init) => {
      lastRequest = { url, init };
      if (url.endsWith("/batches")) return Response.json([batch]);
      if (url.endsWith("/batches/next") || url.endsWith("/retry"))
        return Response.json(batch);
      return Response.json(overviewBody);
    },
  );
  const result = await api.overview("programme-a");
  assert.equal(result.active_batch.id, "batch-a");
  assert.equal(result.can_queue_next, false);
  assert.deepEqual(await api.batches("programme-a"), [batch]);
  assert.equal((await api.queueNextBatch("programme-a")).id, "batch-a");
  assert.equal(lastRequest.init.method, "POST");
  assert.equal(lastRequest.init.body, undefined);
  assert.equal(
    (await api.retryBatch("programme-a", "batch-a")).status,
    "queued",
  );
  assert.equal(
    lastRequest.url,
    "https://api.example/programmes/programme-a/batches/batch-a/retry",
  );
});

const exportRecord = {
  id: "export-a",
  format: "pdf",
  scope: "full",
  selected_days: null,
  content_version: 1,
  status: "completed",
  error_message: null,
  file_size: 2048,
  created_at: "2026-12-10T00:00:00Z",
};

test("createExport posts format and scope, and lists/downloads exports", async () => {
  let lastRequest;
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async (url, init) => {
      lastRequest = { url, init };
      if (init.method === "DELETE") return new Response(null, { status: 204 });
      if (url.endsWith("/exports")) {
        if (init.method === "POST") return Response.json(exportRecord);
        return Response.json([exportRecord]);
      }
      if (url.endsWith("/export-a"))
        return Response.json({
          export: exportRecord,
          download_url: "https://storage.example/export.pdf",
          note: null,
        });
      if (url.endsWith("/retry")) return Response.json(exportRecord);
      return Response.json(programme);
    },
  );
  const created = await api.createExport("programme-a", { format: "pdf" });
  assert.equal(created.id, "export-a");
  assert.deepEqual(JSON.parse(lastRequest.init.body), { format: "pdf" });
  assert.deepEqual(await api.exports("programme-a"), [exportRecord]);
  const download = await api.downloadExport("programme-a", "export-a");
  assert.equal(download.download_url, "https://storage.example/export.pdf");
  assert.equal((await api.retryExport("programme-a", "export-a")).status, "completed");
  await api.remove("programme-a");
  assert.equal(lastRequest.init.method, "DELETE");
});

test("setArchived toggles archived_at through the programme shape", async () => {
  let lastRequest;
  const api = createProgrammeClient(
    "https://api.example",
    async () => "token",
    async (url, init) => {
      lastRequest = { url, init };
      return Response.json({ ...programme, archived_at: "2026-12-10T00:00:00Z" });
    },
  );
  const archived = await api.setArchived("programme-a", true);
  assert.equal(archived.archived_at, "2026-12-10T00:00:00Z");
  assert.deepEqual(JSON.parse(lastRequest.init.body), { archived: true });
  assert.equal(lastRequest.url, "https://api.example/programmes/programme-a/archive");
});
