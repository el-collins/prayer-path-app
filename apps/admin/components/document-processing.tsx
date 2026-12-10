"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { processDocument } from "@/app/library/documents/review-actions";

export type ProcessingJob = {
  id: string;
  kind: string;
  status: string;
  stage: string;
  completed_pages: number;
  total_pages: number;
  attempt_count: number;
  error_message: string | null;
  lease_until: string | null;
};
export function DocumentProcessing({
  documentId,
  jobs,
}: {
  documentId: string;
  jobs: ProcessingJob[];
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const active = jobs.some((job) => ["running", "queued"].includes(job.status));
  const extracted = jobs.some(
    (job) => job.kind === "extract" && job.status === "completed",
  );
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => router.refresh(), 5000);
    return () => clearInterval(timer);
  }, [active, router]);
  async function queue(kind: "extract" | "identify") {
    setBusy(true);
    setMessage("");
    try {
      const result = await processDocument(documentId, kind);
      setMessage(
        result.error ?? "Processing requested. You can leave this page.",
      );
      router.refresh();
    } catch {
      setMessage(
        "Connection interrupted. Refresh to check the job before retrying.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="my-8 space-y-4 rounded-xl border p-5">
      <h2 className="text-xl font-semibold">Extract and review</h2>
      <p>
        Extract page text first (scanned pages use OCR). If an AI adapter is
        configured, prayer identification starts automatically once
        extraction finishes — no need to click it separately. Use
        &quot;Identify prayers / retry&quot; only to retry a failed run, or if
        you&apos;re adding drafts manually instead.
      </p>
      {jobs.map((job) => (
        <div key={job.id} className="border-l-4 border-[#143b33] pl-3">
          <p>
            {job.kind === "extract"
              ? "Text extraction / OCR"
              : "Prayer identification"}
            : {job.status} · {job.completed_pages}/{job.total_pages || "?"}{" "}
            pages · attempt {job.attempt_count}
          </p>
          {job.error_message && <p role="alert">{job.error_message}</p>}
        </div>
      ))}
      <div className="flex flex-wrap gap-4">
        <button
          disabled={busy || extracted}
          onClick={() => queue("extract")}
          className="underline disabled:opacity-50"
        >
          {extracted ? "Text extracted" : "Extract text / retry"}
        </button>
        <button
          disabled={busy || !extracted}
          onClick={() => queue("identify")}
          className="underline disabled:opacity-50"
        >
          Identify prayers / retry
        </button>
        {extracted && (
          <Link
            className="underline"
            href={`/library/documents/${documentId}/review`}
          >
            Review extracted pages
          </Link>
        )}
      </div>
      {active && (
        <p className="text-sm">
          Status refreshes automatically. A stalled job can be retried after its
          processing lease expires (up to 15 minutes).
        </p>
      )}
      <p role="status">{message}</p>
    </section>
  );
}
