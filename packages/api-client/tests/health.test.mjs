import assert from "node:assert/strict";
import { test } from "node:test";
import { getReadiness } from "../src/index.ts";

test("requests the configured API and validates readiness", async () => {
  const body = { status: "ready", checks: { database: "ok", redis: "ok" } };
  const result = await getReadiness("https://example.com/api/v1/", {
    fetch: async (url, options) => {
      assert.equal(url, "https://example.com/api/v1/health/ready");
      assert.equal(options.cache, "no-store");
      return Response.json(body);
    },
  });
  assert.deepEqual(result, body);
});

test("503 reports an unavailable dependency without hiding the result", async () => {
  const body = {
    status: "unavailable",
    checks: { database: "unavailable", redis: "ok" },
  };
  assert.deepEqual(
    await getReadiness("https://example.com/api/v1", {
      fetch: async () => Response.json(body, { status: 503 }),
    }),
    body,
  );
});

test("rejects invalid and contradictory API responses", async () => {
  for (const body of [
    {},
    { status: "ready", checks: { database: "unavailable", redis: "ok" } },
  ]) {
    await assert.rejects(
      getReadiness("https://example.com/api/v1", {
        fetch: async () => Response.json(body),
      }),
      /unexpected response/,
    );
  }
});

test("request timeout aborts the fetch", async () => {
  await assert.rejects(
    getReadiness("https://example.com/api/v1", {
      timeoutMs: 10,
      fetch: async (_url, { signal }) =>
        new Promise((_resolve, reject) => {
          signal.addEventListener("abort", () => reject(new Error("aborted")));
        }),
    }),
    /timed out/,
  );
});

test("network failures have a useful connection message", async () => {
  await assert.rejects(
    getReadiness("https://example.com/api/v1", {
      fetch: async () => {
        throw new TypeError("Failed to fetch");
      },
    }),
    /Check your internet connection/,
  );
});
