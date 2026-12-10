"use client";
import type { User } from "@prayerpath/auth";

let pending: Promise<unknown> = Promise.resolve();

export function syncAdminSession(user: User | null): Promise<Response> {
  const sync = async () =>
    fetch(
      "/api/session",
      user
        ? {
            signal: AbortSignal.timeout(15000),
            method: "POST",
            headers: { Authorization: `Bearer ${await user.getIdToken()}` },
          }
        : { method: "DELETE", signal: AbortSignal.timeout(15000) },
    );
  // Finish token-refresh responses before logout clears the cookie.
  const result = pending.then(sync, sync);
  pending = result.catch(() => undefined);
  return result;
}
