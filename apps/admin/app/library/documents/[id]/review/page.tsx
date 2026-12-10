import Link from "next/link";
import { redirect } from "next/navigation";
import { libraryRequest, type AdminCategory } from "@/lib/library";
import { sessionToken } from "@/lib/session";
import { DocumentDownload } from "@/components/document-download";
import {
  ManualPointForm,
  PrayerReviewForm,
  type ReviewPoint,
} from "@/components/prayer-review-form";
import { SessionControls } from "@/components/session-controls";

type Page = {
  id: string;
  page_number: number;
  text: string;
  ocr_used: boolean;
  needs_review: boolean;
  identified: boolean;
};
export default async function Review({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ page?: string }>;
}) {
  if (!(await sessionToken())) redirect("/sign-in");
  const { id } = await params;
  if (!/^[a-f0-9-]{36}$/i.test(id)) redirect("/library/documents");
  const raw = Number((await searchParams).page ?? 1);
  const number = Number.isInteger(raw) && raw > 0 && raw <= 500 ? raw : 1;
  const result = await (async () => {
    const [pages, categories] = await Promise.all([
      libraryRequest<Page[]>(
        `documents/${id}/pages?offset=${number - 1}&limit=2`,
      ),
      libraryRequest<AdminCategory[]>("categories"),
    ]);
    const page = pages[0];
    const points = page
      ? await libraryRequest<ReviewPoint[]>(`pages/${page.id}/points`)
      : [];
    return { page, hasNext: pages.length > 1, categories, points };
  })().catch(() => null);
  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <header className="mb-8 flex flex-wrap justify-between gap-4">
        <Link className="underline" href={`/library/documents/${id}`}>
          ← Document details
        </Link>
        <SessionControls />
      </header>
      <h1 className="font-serif text-4xl">Review prayer points</h1>
      <p className="my-4">
        Compare each draft with the source. Editing display wording preserves
        the original extraction. Approval makes a point eligible only after its
        guide is published.
      </p>
      <DocumentDownload id={id} />
      {!result ? (
        <p role="alert" className="my-6">
          Unable to load review data. Check your session and retry.
        </p>
      ) : !result.page ? (
        <p className="my-6">
          No extracted page here. Run text extraction from the document details
          first.
        </p>
      ) : (
        <>
          <nav aria-label="Source pages" className="my-6 flex gap-4">
            {number > 1 && (
              <Link className="underline" href={`?page=${number - 1}`}>
                Previous page
              </Link>
            )}
            <span>Source page {result.page.page_number}</span>
            {result.hasNext && (
              <Link className="underline" href={`?page=${number + 1}`}>
                Next page
              </Link>
            )}
          </nav>
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <section>
              <h2 className="mb-3 text-xl font-semibold">
                Extracted page text
              </h2>
              <p className="mb-3">
                {result.page.ocr_used
                  ? "OCR was used."
                  : "PDF text extraction."}{" "}
                {result.page.needs_review &&
                  "Low text quality: compare carefully with the original PDF."}
              </p>
              <pre className="max-h-[36rem] overflow-auto whitespace-pre-wrap rounded-xl border bg-white p-5 font-sans">
                {result.page.text || "This page contains no readable text."}
              </pre>
              <ManualPointForm key={result.page.id} pageId={result.page.id} />
            </section>
            <section className="space-y-5">
              <h2 className="text-xl font-semibold">Prayer points</h2>
              <p className="text-sm">
                AI-identified points are approved automatically and publish
                as-is. Spot-check them here and reject or edit any that are
                wrong. Points you add manually below start as drafts and need
                approval first.
              </p>
              {result.points.length === 0 && (
                <p>
                  No prayer points on this page yet. Add a draft from the source
                  text or run AI identification.
                </p>
              )}
              {result.points.map((point) => (
                <PrayerReviewForm
                  key={`${point.id}:${point.version}`}
                  point={point}
                  categories={result.categories}
                />
              ))}
            </section>
          </div>
        </>
      )}
    </main>
  );
}
