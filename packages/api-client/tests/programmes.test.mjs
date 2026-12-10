import test from "node:test";
import assert from "node:assert/strict";
import { createProgrammeClient } from "../src/programmes.ts";

const programme = {
  id: "programme-a",
  name: "Prayer",
  total_days: 2,
  prayers_per_day: 3,
  generation_mode: "original",
  distribution_strategy: "balanced",
  plan_version: 1,
  batch_size: 5,
  guide_snapshots: [{ id: "guide-a", title: "Guide" }],
  created_at: "2026-12-10T00:00:00Z",
};
const batch = {
  id: "batch-a",
  start_day: 1,
  end_day: 2,
  status: "queued",
  attempt_count: 0,
  error_message: null,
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
