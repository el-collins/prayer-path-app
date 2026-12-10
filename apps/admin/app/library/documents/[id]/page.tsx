import Link from "next/link";
import {
  DocumentProcessing,
  type ProcessingJob,
} from "@/components/document-processing";
import { redirect } from "next/navigation";
import { sessionToken } from "@/lib/session";
import { libraryRequest } from "@/lib/library";
import { DocumentUpload } from "@/components/document-upload";
import { DocumentDownload } from "@/components/document-download";
import { SessionControls } from "@/components/session-controls";
import type { SourceDocument } from "../actions";

export default async function DocumentDetail({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  if (!(await sessionToken())) redirect("/sign-in");
  const { id } = await params;
  const document = /^[a-f0-9-]{36}$/i.test(id)
    ? await libraryRequest<SourceDocument>(`documents/${id}`).catch(() => null)
    : null;
  const jobs = document
    ? await libraryRequest<ProcessingJob[]>(`documents/${id}/jobs`).catch(
        () => null,
      )
    : null;
  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <header className="mb-8 flex flex-wrap justify-between gap-4">
        <Link href="/library/documents" className="underline">
          ← Documents
        </Link>
        <SessionControls />
      </header>
      {!document ? (
        <p role="alert">
          Document unavailable. Check your session and try again from the
          document list.
        </p>
      ) : (
        <>
          <h1 className="font-serif text-4xl">{document.title}</h1>
          <dl className="my-6 space-y-3">
            <div>
              <dt className="font-semibold">Original filename</dt>
              <dd>{document.original_filename}</dd>
            </div>
            <div>
              <dt className="font-semibold">File size</dt>
              <dd>{document.file_size.toLocaleString()} bytes</dd>
            </div>
            <div>
              <dt className="font-semibold">Status</dt>
              <dd>
                {document.processing_status === "uploaded"
                  ? "Uploaded"
                  : "Pending upload"}
              </dd>
            </div>
            <div>
              <dt className="font-semibold">Created</dt>
              <dd>{new Date(document.created_at).toISOString()}</dd>
            </div>
          </dl>
          {document.processing_status === "uploaded" ? (
            <>
              <DocumentDownload id={document.id} />
              {jobs ? (
                <DocumentProcessing documentId={document.id} jobs={jobs} />
              ) : (
                <p role="alert">
                  Processing status unavailable. Refresh to retry.
                </p>
              )}
            </>
          ) : (
            <DocumentUpload guideId={document.guide_id} existing={document} />
          )}
        </>
      )}
    </main>
  );
}
