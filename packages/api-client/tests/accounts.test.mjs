import assert from "node:assert/strict";
import test from "node:test";
import { ApiError, createAccountClient } from "../src/accounts.ts";

const user = {
  id: "alice",
  email: "alice@example.test",
  email_verified: true,
  display_name: "Alice",
  role: "user",
  is_active: true,
  created_at: "2026-12-09",
  updated_at: "2026-12-09",
};

test("profile requests use fresh bearer tokens, no-store and only editable fields", async () => {
  const calls = [];
  let issued = 0;
  const client = createAccountClient(
    "https://api.example/api/v1/",
    async () => `token-${++issued}`,
    async (url, options) => {
      calls.push({ url, options });
      return Response.json(user);
    },
  );
  assert.deepEqual(await client.me(), user);
  await client.updateProfile(" Alice ");
  assert.equal(calls[0].url, "https://api.example/api/v1/me");
  assert.equal(calls[1].options.headers.Authorization, "Bearer token-2");
  assert.equal(calls[1].options.cache, "no-store");
  assert.equal(calls[1].options.method, "PATCH");
  assert.deepEqual(JSON.parse(calls[1].options.body), {
    display_name: "Alice",
  });
});

test("authentication and permission failures retain their status without exposing server bodies", async () => {
  for (const status of [401, 403, 500]) {
    const client = createAccountClient(
      "https://api.example",
      async () => "token",
      async () => new Response("private diagnostic", { status }),
    );
    await assert.rejects(
      client.me(),
      (error) =>
        error instanceof ApiError &&
        error.status === status &&
        !error.message.includes("private"),
    );
  }
});

test("rejects invalid profile roles and category responses", async () => {
  const client = createAccountClient(
    "https://api.example",
    async () => "token",
    async () => Response.json({ ...user, role: "owner" }),
  );
  await assert.rejects(client.me(), /unexpected profile/);
  await assert.rejects(client.categories(), /unexpected categories/);
});
