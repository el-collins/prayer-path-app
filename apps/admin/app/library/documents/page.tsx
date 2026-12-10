import Link from "next/link";
import { redirect } from "next/navigation";
import { sessionToken } from "@/lib/session";
import { libraryRequest } from "@/lib/library";
import { SessionControls } from "@/components/session-controls";
import type { SourceDocument } from "./actions";

export default async function Documents({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  if (!(await sessionToken())) redirect("/sign-in");
  const raw = Number((await searchParams).page ?? 1);
  const page = Number.isSafeInteger(raw) && raw > 0 && raw <= 100000 ? raw : 1;
  const result = await libraryRequest<SourceDocument[]>(
    `documents?offset=${(page - 1) * 20}&limit=20`,
  ).then(
    (documents) => ({ documents, error: "" }),
    () => ({
      documents: null,
      error:
        "Unable to load documents. Check your administrator session, API and database migrations.",
    }),
  );
  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <header className="mb-8 flex flex-wrap justify-between gap-4">
        <Link href="/library" className="underline">
          ← Prayer library
        </Link>
        <SessionControls />
      </header>
      <h1 className="font-serif text-4xl">Source documents</h1>
      <p className="my-4">
        Upload PDFs from a draft guide in the library. Pending documents can be
        resumed below.
      </p>
      {result.error && (
        <p role="alert">
          {result.error}{" "}
          <Link href="/library/documents" className="underline">
            Retry
          </Link>
        </p>
      )}
      {result.documents?.length === 0 && <p>No documents on this page.</p>}
      <ul className="space-y-3">
        {result.documents?.map((document) => (
          <li key={document.id} className="rounded-xl border bg-white p-5">
            <Link
              href={`/library/documents/${document.id}`}
              className="font-semibold underline"
            >
              {document.title}
            </Link>
            <p className="mt-2 text-sm">
              {document.original_filename} ·{" "}
              {(document.file_size / 1024 / 1024).toFixed(2)} MB ·{" "}
              {document.processing_status === "uploaded"
                ? "Uploaded"
                : "Pending upload"}
            </p>
          </li>
        ))}
      </ul>
      <nav className="my-6 flex gap-4" aria-label="Document pages">
        {page > 1 && (
          <Link href={`?page=${page - 1}`} className="underline">
            Previous
          </Link>
        )}
        <span>Page {page}</span>
        {result.documents?.length === 20 && (
          <Link href={`?page=${page + 1}`} className="underline">
            Next
          </Link>
        )}
      </nav>
    </main>
  );
}
