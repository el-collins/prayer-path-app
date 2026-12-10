export type Readiness = {
  status: "ready" | "unavailable";
  checks: {
    database: "ok" | "unavailable";
    redis: "ok" | "unavailable";
  };
};

function isReadiness(value: unknown): value is Readiness {
  if (typeof value !== "object" || value === null) return false;
  if (!("status" in value) || !("checks" in value)) return false;
  const checks = value.checks;
  if (typeof checks !== "object" || checks === null) return false;
  if (!("database" in checks) || !("redis" in checks)) return false;
  const validCheck = (entry: unknown) =>
    entry === "ok" || entry === "unavailable";
  if (!validCheck(checks.database) || !validCheck(checks.redis)) return false;
  const ready = checks.database === "ok" && checks.redis === "ok";
  return value.status === (ready ? "ready" : "unavailable");
}

export async function getReadiness(
  baseUrl: string,
  options: { fetch?: typeof fetch; timeoutMs?: number } = {},
): Promise<Readiness> {
  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(),
    options.timeoutMs ?? 12000,
  );
  try {
    const request = options.fetch ?? globalThis.fetch;
    const response = await request(
      `${baseUrl.replace(/\/+$/, "")}/health/ready`,
      {
        headers: { Accept: "application/json" },
        signal: controller.signal,
        cache: "no-store",
      },
    );
    if (response.status !== 200 && response.status !== 503) {
      throw new Error("The service could not be reached. Please try again.");
    }
    const body: unknown = await response.json();
    if (!isReadiness(body)) {
      throw new Error("The service returned an unexpected response.");
    }
    if ((response.status === 200) !== (body.status === "ready")) {
      throw new Error("The service returned an unexpected response.");
    }
    return body;
  } catch (error) {
    if (controller.signal.aborted) {
      throw new Error("The connection timed out. Please try again.");
    }
    if (error instanceof TypeError) {
      throw new Error(
        "Unable to connect. Check your internet connection and try again.",
      );
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
