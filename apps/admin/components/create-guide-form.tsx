"use client";

import { useActionState } from "react";
import { createGuide } from "@/app/library/actions";
import { DocumentUpload } from "./document-upload";
import type { AdminCategory } from "@/lib/library";

const input =
  "mt-1 block w-full rounded-lg border border-[#143b33]/25 bg-white px-3 py-2";

export function CreateGuideForm({
  categories,
}: {
  categories: AdminCategory[];
}) {
  const [state, action, pending] = useActionState(createGuide, {
    message: "",
    ok: false,
    guide: null,
  });
  if (state.guide)
    return (
      <div className="space-y-4">
        <p role="status" className="text-[#143b33]">
          {state.message}
        </p>
        <p className="font-semibold">{state.guide.title}</p>
        <DocumentUpload guideId={state.guide.id} />
      </div>
    );
  return (
    <form action={action} className="space-y-4">
      <fieldset disabled={pending} className="space-y-4 disabled:opacity-60">
        <label className="block">
          Title
          <input className={input} name="title" required maxLength={200} />
        </label>
        <label className="block">
          Category
          <select className={input} name="category_id" defaultValue="">
            <option value="">Uncategorised</option>
            {categories.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
                {item.is_active ? "" : " (inactive)"}
              </option>
            ))}
          </select>
        </label>
        <label className="block">
          Publisher
          <input className={input} name="publisher" maxLength={200} />
        </label>
        <label className="block">
          Publication date
          <input className={input} name="publication_date" type="date" />
        </label>
        <label className="block">
          Description
          <textarea className={input} name="description" rows={3} maxLength={2000} />
        </label>
        <button
          className="rounded-lg bg-[#143b33] px-5 py-2 font-semibold text-white"
          type="submit"
        >
          {pending ? "Saving…" : "Create guide"}
        </button>
      </fieldset>
      <p
        role={state.ok ? "status" : "alert"}
        className={state.ok ? "text-[#143b33]" : "text-red-700"}
      >
        {state.message}
      </p>
    </form>
  );
}
