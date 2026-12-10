import Link from "next/link";
import { GuidePublication } from "@/components/prayer-review-form";
import { DocumentUpload } from "@/components/document-upload";
import { redirect } from "next/navigation";
import { ApiError } from "@prayerpath/api-client/accounts";
import { CreateGuideForm } from "@/components/create-guide-form";
import { LibraryForm } from "@/components/library-form";
import { SessionControls } from "@/components/session-controls";
import { libraryRequest, type AdminCategory, type Guide } from "@/lib/library";
import { serverApi, sessionToken } from "@/lib/session";
import type { SourceDocument } from "@/app/library/documents/actions";

export default async function Library({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const token = await sessionToken();
  if (!token) redirect("/sign-in");
  const rawPage = Number((await searchParams).page ?? 1);
  const page =
    Number.isSafeInteger(rawPage) && rawPage > 0 && rawPage <= 100000
      ? rawPage
      : 1;
  const result = await (async () => {
    await serverApi(token).adminOverview();
    const [categories, guides] = await Promise.all([
      libraryRequest<AdminCategory[]>("categories"),
      libraryRequest<Guide[]>(`guides?limit=20&offset=${(page - 1) * 20}`),
    ]);
    const draftGuides = guides.filter((guide) => guide.status === "draft");
    const documentLists = await Promise.all(
      draftGuides.map((guide) =>
        libraryRequest<SourceDocument[]>(
          `documents?guide_id=${guide.id}&limit=1`,
        ).catch(() => [] as SourceDocument[]),
      ),
    );
    const documentByGuideId = new Map<string, SourceDocument>();
    draftGuides.forEach((guide, index) => {
      const document = documentLists[index][0];
      if (document) documentByGuideId.set(guide.id, document);
    });
    return { categories, guides, documentByGuideId };
  })().then(
    (data) => ({ data, error: null }),
    (error: unknown) => ({ data: null, error }),
  );
  if (
    result.error instanceof ApiError &&
    [401, 403].includes(result.error.status)
  )
    redirect("/sign-in");
  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <Link href="/" className="underline">
          ← Dashboard
        </Link>
        <SessionControls />
      </header>
      <h1 className="font-serif text-4xl">Prayer library</h1>
      <Link href="/library/documents" className="my-4 inline-block underline">
        View source documents
      </Link>
      <p className="my-4 text-[#465c55]">
        Organise guides and categories, upload private source PDFs, and
        publish once extraction finishes. Extracted prayers are approved
        automatically — spot-check them from a document&apos;s review page and
        reject or edit any that are wrong. Draft guides are not visible to
        members.
      </p>
      {!result.data ? (
        <section role="alert" className="my-8">
          <p>
            The library could not be loaded. Check the API and database
            migrations, then try again.
          </p>
          <Link className="underline" href="/library">
            Retry
          </Link>
        </section>
      ) : (
        <>
          <section className="my-8 grid items-start gap-6 md:grid-cols-2">
            <details className="rounded-xl border p-5">
              <summary className="mb-4 cursor-pointer text-xl font-semibold">
                Create a guide
              </summary>
              <CreateGuideForm categories={result.data.categories} />
            </details>
            <details className="rounded-xl border p-5">
              <summary className="mb-4 cursor-pointer text-xl font-semibold">
                Create a category
              </summary>
              <LibraryForm kind="categories" />
            </details>
          </section>
          <section aria-labelledby="guides-heading">
            <h2 id="guides-heading" className="mb-4 text-2xl font-semibold">
              Guides
            </h2>
            {result.data.guides.length === 0 && (
              <p className="my-6">
                No guides on this page.
                {page === 1
                  ? " Create your first guide above."
                  : " Return to the previous page."}
              </p>
            )}
            <div className="space-y-3">
              {result.data.guides.map((guide) => {
                const document = result.data!.documentByGuideId.get(guide.id);
                const documentStatus =
                  guide.status !== "draft"
                    ? null
                    : document
                      ? document.processing_status === "uploaded"
                        ? "PDF uploaded"
                        : "PDF upload pending"
                      : "No PDF yet";
                return (
                <details
                  key={guide.id}
                  className="rounded-xl border bg-white p-5"
                >
                  <summary className="mb-3 cursor-pointer font-semibold">
                    {guide.title}{" "}
                    <span className="ml-2 text-sm font-normal">
                      {guide.status} · {guide.approved_point_count}/
                      {guide.total_point_count} approved
                      {documentStatus ? ` · ${documentStatus}` : ""}
                    </span>
                  </summary>
                  <GuidePublication
                    guideId={guide.id}
                    published={guide.status === "published"}
                    approvedPointCount={guide.approved_point_count}
                    totalPointCount={guide.total_point_count}
                  />
                  {guide.status !== "published" ? (
                    <LibraryForm
                      kind="guides"
                      guide={guide}
                      categories={result.data!.categories}
                    />
                  ) : (
                    <p>Unpublish this guide before editing its metadata.</p>
                  )}
                  {guide.status === "draft" && (
                    <DocumentUpload guideId={guide.id} existing={document} />
                  )}
                </details>
                );
              })}
            </div>
            <nav aria-label="Guide pages" className="my-6 flex gap-5">
              {page > 1 && (
                <Link className="underline" href={`/library?page=${page - 1}`}>
                  Previous
                </Link>
              )}
              <span>Page {page}</span>
              {result.data.guides.length === 20 && (
                <Link className="underline" href={`/library?page=${page + 1}`}>
                  Next
                </Link>
              )}
            </nav>
          </section>
          <section aria-labelledby="categories-heading">
            <h2 id="categories-heading" className="mb-4 text-2xl font-semibold">
              Categories
            </h2>
            <p className="mb-4 text-[#465c55]">
              Deactivate a category to hide it from member category lists
              while keeping existing guide references. A category can only be
              permanently deleted once no guide still references it.
            </p>
            <div className="grid items-start gap-3 md:grid-cols-2">
              {result.data.categories.map((category) => (
                <details
                  key={category.id}
                  className="rounded-xl border bg-white p-5"
                >
                  <summary className="mb-3 cursor-pointer font-semibold">
                    {category.name}
                    {category.is_active ? "" : " · Inactive"}
                  </summary>
                  <LibraryForm kind="categories" category={category} />
                </details>
              ))}
            </div>
          </section>
        </>
      )}
    </main>
  );
}
