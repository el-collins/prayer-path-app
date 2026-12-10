import assert from "node:assert/strict";
import test from "node:test";
import { createSecureStorage } from "../src/lib/secure-storage.ts";

function fixture() {
  const items = new Map();
  const store = {
    getItemAsync: async (key) => items.get(key) ?? null,
    setItemAsync: async (key, value) => {
      assert.match(key, /^[a-zA-Z0-9_.-]+$/);
      assert.ok(Buffer.byteLength(value, "utf8") <= 1800);
      items.set(key, value);
    },
    deleteItemAsync: async (key) => {
      items.delete(key);
    },
  };
  return { items, store, storage: createSecureStorage(store) };
}

test("large Unicode sessions round-trip within native item size limits and clear on sign-out", async () => {
  const { items, storage } = fixture();
  const value = JSON.stringify({
    refreshToken: "token".repeat(1500),
    name: "🙏".repeat(500),
  });
  await storage.setItem("firebase:authUser:example:[DEFAULT]", value);
  assert.ok(items.size > 2);
  assert.equal(
    await storage.getItem("firebase:authUser:example:[DEFAULT]"),
    value,
  );
  await storage.removeItem("firebase:authUser:example:[DEFAULT]");
  assert.equal(
    await storage.getItem("firebase:authUser:example:[DEFAULT]"),
    null,
  );
  assert.equal(items.size, 0);
});

test("failed refresh writes preserve the previous complete session", async () => {
  const { items, storage, store } = fixture();
  await storage.setItem("auth", "previous-session");
  const original = store.setItemAsync;
  let writes = 0;
  store.setItemAsync = async (key, value) => {
    if (++writes === 2) throw new Error("Storage unavailable");
    return original(key, value);
  };
  await assert.rejects(
    storage.setItem("auth", "new-session".repeat(100)),
    /Storage unavailable/,
  );
  assert.equal(await storage.getItem("auth"), "previous-session");
  assert.equal(items.size, 2);
});

test("concurrent token refreshes and logout are serialized", async () => {
  const { items, storage } = fixture();
  await Promise.all([
    storage.setItem("auth", "first"),
    storage.setItem("auth", "second"),
    storage.removeItem("auth"),
  ]);
  assert.equal(await storage.getItem("auth"), null);
  assert.equal(items.size, 0);
});
