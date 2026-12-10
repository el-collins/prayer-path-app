import assert from "node:assert/strict";
import test from "node:test";
import { syncAdminSession } from "../lib/browser-session.ts";

test("logout waits for a pending token refresh and leaves the session cookie cleared", async () => {
  const original = globalThis.fetch;
  let release;
  const gate = new Promise((resolve) => {
    release = resolve;
  });
  let cookie = "previous";
  globalThis.fetch = async (_url, options) => {
    if (options.method === "POST") {
      await gate;
      cookie = options.headers.Authorization;
    } else cookie = null;
    return Response.json({ ok: true });
  };
  try {
    const refresh = syncAdminSession({
      getIdToken: async () => "refreshed-token",
    });
    const logout = syncAdminSession(null);
    release();
    await Promise.all([refresh, logout]);
    assert.equal(cookie, null);
  } finally {
    globalThis.fetch = original;
  }
});

test("logout can clear the session after a failed refresh", async () => {
  const original = globalThis.fetch;
  let deleted = false;
  globalThis.fetch = async (_url, options) => {
    if (options.method === "POST") throw new Error("Network failure");
    deleted = true;
    return Response.json({ ok: true });
  };
  try {
    await assert.rejects(
      syncAdminSession({ getIdToken: async () => "token" }),
      /Network failure/,
    );
    await syncAdminSession(null);
    assert.equal(deleted, true);
  } finally {
    globalThis.fetch = original;
  }
});
