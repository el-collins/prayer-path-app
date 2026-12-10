"use client";

import { getReadiness } from "@prayerpath/api-client";
import { useQuery } from "@tanstack/react-query";

export function ConnectionCheck() {
  const query = useQuery({
    queryKey: ["readiness"],
    queryFn: () =>
      getReadiness(
        process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1",
      ),
    enabled: false,
    retry: false,
  });

  return (
    <section className="rounded-2xl border border-[#143b33]/15 bg-white p-6 sm:p-8">
      <h2 className="text-xl font-semibold">Service connection</h2>
      <p className="mt-2 text-[#465c55]">
        Check whether the API and its supporting services are available.
      </p>
      <div className="my-5 text-sm" role="status" aria-live="polite">
        {query.isFetching ? (
          <p>Checking connection…</p>
        ) : query.isError ? (
          <p>{query.error.message}</p>
        ) : query.data ? (
          <p>
            API connected · Database: {query.data.checks.database} · Redis:{" "}
            {query.data.checks.redis}
          </p>
        ) : (
          <p>Connection has not been checked.</p>
        )}
      </div>
      <button
        type="button"
        onClick={() => void query.refetch()}
        disabled={query.isFetching}
        className="min-h-12 rounded-lg bg-[#143b33] px-6 py-3 font-semibold text-white disabled:opacity-60"
      >
        {query.isFetching ? "Checking…" : "Check connection"}
      </button>
    </section>
  );
}
