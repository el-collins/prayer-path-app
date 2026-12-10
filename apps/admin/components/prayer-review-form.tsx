"use client";
import { useActionState } from "react";
import { reviewAction } from "@/app/library/documents/review-actions";
import type { AdminCategory } from "@/lib/library";

export type ReviewPoint = {
  id: string;
  original_source_text: string;
  approved_display_text: string | null;
  category_id: string | null;
  scripture_references: string[];
  review_status: string;
  review_note: string | null;
  version: number;
  extraction_metadata: Record<string, string>;
};
const input = "mt-1 block w-full rounded border bg-white p-2";
export function PrayerReviewForm({
  point,
  categories,
}: {
  point: ReviewPoint;
  categories: AdminCategory[];
}) {
  const [state, action, pending] = useActionState(reviewAction, {
    ok: false,
    message: "",
  });
  return (
    <form action={action} className="space-y-4 rounded-xl border bg-white p-5">
      <input name="action" value="point" type="hidden" />
      <input name="id" value={point.id} type="hidden" />
      <input name="version" value={point.version} type="hidden" />
      <p className="font-semibold">
        {point.review_status} · version {point.version}
      </p>
      <p className="text-sm">
        Extraction: {point.extraction_metadata.provider}
        {point.extraction_metadata.confidence
          ? ` · confidence ${point.extraction_metadata.confidence}`
          : ""}
      </p>
      <details>
        <summary className="cursor-pointer">
          Original source wording (preserved)
        </summary>
        <pre className="mt-2 whitespace-pre-wrap font-sans">
          {point.original_source_text}
        </pre>
      </details>
      <fieldset disabled={pending} className="space-y-4 disabled:opacity-50">
        <label className="block">
          Approved display wording
          <textarea
            name="text"
            className={input}
            rows={5}
            maxLength={10000}
            required
            defaultValue={
              point.approved_display_text ?? point.original_source_text
            }
          />
        </label>
        <label className="block">
          Scripture references (one per line)
          <textarea
            name="scriptures"
            className={input}
            rows={2}
            defaultValue={point.scripture_references.join("\n")}
          />
        </label>
        <label className="block">
          Category
          <select
            name="category_id"
            className={input}
            defaultValue={point.category_id ?? ""}
          >
            <option value="">Uncategorised</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block">
          Review note
          <textarea
            name="note"
            className={input}
            rows={2}
            maxLength={500}
            defaultValue={point.review_note ?? ""}
          />
        </label>
        <div className="flex flex-wrap gap-4">
          <button name="status" value="draft" className="underline">
            Save draft
          </button>
          <button
            name="status"
            value="approved"
            className="rounded bg-[#143b33] px-4 py-2 text-white"
          >
            Approve
          </button>
          <button name="status" value="rejected" className="underline">
            Reject
          </button>
        </div>
      </fieldset>
      <p role={state.ok ? "status" : "alert"}>{state.message}</p>
    </form>
  );
}
export function ManualPointForm({ pageId }: { pageId: string }) {
  const [state, action, pending] = useActionState(reviewAction, {
    ok: false,
    message: "",
  });
  return (
    <form action={action} className="my-5 space-y-3 rounded-xl border p-4">
      <input name="action" value="create" type="hidden" />
      <input name="id" value={pageId} type="hidden" />
      <label className="block">
        Add a draft from this page
        <textarea
          name="text"
          rows={5}
          className={input}
          required
          maxLength={10000}
          placeholder="Copy an exact passage from the page text, preserving line breaks."
        />
      </label>
      <button disabled={pending} className="underline disabled:opacity-50">
        {pending ? "Saving…" : "Create draft prayer"}
      </button>
      <p role={state.ok ? "status" : "alert"}>{state.message}</p>
    </form>
  );
}
export function GuidePublication({
  guideId,
  published,
  approvedPointCount,
  totalPointCount,
}: {
  guideId: string;
  published: boolean;
  approvedPointCount: number;
  totalPointCount: number;
}) {
  const [state, action, pending] = useActionState(reviewAction, {
    ok: false,
    message: "",
  });
  return (
    <form action={action} className="my-4">
      <input name="action" value="publish" type="hidden" />
      <input name="id" value={guideId} type="hidden" />
      <input name="published" value={String(!published)} type="hidden" />
      <p className="mb-2 text-sm">
        {approvedPointCount} of {totalPointCount} prayer
        {totalPointCount === 1 ? "" : "s"} approved
      </p>
      <button disabled={pending} className="underline disabled:opacity-50">
        {published ? "Unpublish guide" : "Publish approved prayers"}
      </button>
      <p role={state.ok ? "status" : "alert"}>{state.message}</p>
    </form>
  );
}
