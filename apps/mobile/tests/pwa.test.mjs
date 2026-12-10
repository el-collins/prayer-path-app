import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import vm from "node:vm";

const publicDirectory = new URL("../public/", import.meta.url);
const workerSource = await readFile(new URL("sw.js", publicDirectory), "utf8");

function worker(overrides = {}) {
  const handlers = {};
  vm.runInNewContext(workerSource, {
    URL,
    Response,
    self: {
      location: { origin: "https://prayerpath.example" },
      addEventListener: (name, handler) => {
        handlers[name] = handler;
      },
    },
    ...overrides,
  });
  return handlers;
}

test("offline navigation returns the offline page", async () => {
  let response;
  const handlers = worker({
    fetch: async () => {
      throw new TypeError("offline");
    },
    caches: {
      open: async () => ({ match: async () => new Response("Offline page") }),
    },
  });
  handlers.fetch({
    request: {
      method: "GET",
      mode: "navigate",
      url: "https://prayerpath.example/programmes",
    },
    respondWith: (value) => {
      response = value;
    },
  });
  assert.equal(await (await response).text(), "Offline page");
});

test("API traffic, writes and cross-origin requests are never intercepted", () => {
  const handlers = worker();
  for (const request of [
    {
      method: "GET",
      mode: "navigate",
      url: "https://prayerpath.example/api/v1/me",
    },
    {
      method: "GET",
      mode: "cors",
      url: "https://prayerpath.example/programmes",
    },
    {
      method: "POST",
      mode: "navigate",
      url: "https://prayerpath.example/programmes",
    },
    { method: "GET", mode: "navigate", url: "https://api.example/programmes" },
  ]) {
    handlers.fetch({
      request,
      respondWith: () => assert.fail("Must not intercept"),
    });
  }
});

test("worker upgrades delete only obsolete PrayerPath offline caches", async () => {
  const deleted = [];
  let completed;
  const handlers = worker({
    caches: {
      keys: async () => [
        "prayerpath-offline-v0",
        "prayerpath-offline-v1",
        "another-app",
      ],
      delete: async (name) => deleted.push(name),
    },
  });
  handlers.activate({
    waitUntil: (value) => {
      completed = value;
    },
  });
  await completed;
  assert.deepEqual(deleted, ["prayerpath-offline-v0"]);
});

test("manifest icons exist and declare their actual square dimensions", async () => {
  const manifest = JSON.parse(
    await readFile(new URL("manifest.webmanifest", publicDirectory)),
  );
  assert.equal(manifest.name, "PrayerPath");
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.start_url, "/");
  for (const icon of manifest.icons) {
    const data = await readFile(new URL(icon.src.slice(1), publicDirectory));
    const width = data.readUInt32BE(16);
    const height = data.readUInt32BE(20);
    assert.equal(width, height);
    assert.ok(width >= 512);
    assert.equal(icon.sizes, `${width}x${height}`);
  }
});
