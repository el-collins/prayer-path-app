"use client";

import { useActionState, useState } from "react";
import { deleteCategory, saveLibraryRecord } from "@/app/library/actions";
import type { AdminCategory, Guide } from "@/lib/library";

const input =
  "mt-1 block w-full rounded-lg border border-[#143b33]/25 bg-white px-3 py-2";
export function LibraryForm({
  kind,
  category,
  guide,
  categories = [],
}: {
  kind: "categories" | "guides";
  category?: AdminCategory;
  guide?: Guide;
  categories?: AdminCategory[];
}) {
  const [state, action, pending] = useActionState(saveLibraryRecord, {
    message: "",
    ok: false,
  });
  const [deleteState, deleteAction, deletePending] = useActionState(
    deleteCategory,
    { message: "", ok: false },
  );
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  return (
    <form action={action} className="space-y-4">
      <input type="hidden" name="kind" value={kind} />
      <input type="hidden" name="id" value={category?.id ?? guide?.id ?? ""} />
      <fieldset disabled={pending} className="space-y-4 disabled:opacity-60">
        {kind === "categories" ? (
          <>
            <label className="block">
              Name
              <input
                className={input}
                name="name"
                defaultValue={category?.name}
                required
                maxLength={100}
              />
            </label>
            <label className="block">
              Slug
              <input
                className={input}
                name="slug"
                defaultValue={category?.slug}
                required
                maxLength={100}
                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                placeholder="church-growth"
              />
            </label>
            <label className="block">
              Display order
              <input
                className={input}
                name="sort_order"
                type="number"
                min={0}
                max={10000}
                defaultValue={category?.sort_order ?? 0}
                required
              />
            </label>
            <label className="flex gap-2">
              <input
                type="checkbox"
                name="is_active"
                defaultChecked={category?.is_active ?? true}
              />{" "}
              Available to members
            </label>
          </>
        ) : (
          <>
            <label className="block">
              Title
              <input
                className={input}
                name="title"
                defaultValue={guide?.title}
                required
                maxLength={200}
              />
            </label>
            <label className="block">
              Category
              <select
                className={input}
                name="category_id"
                defaultValue={guide?.category_id ?? ""}
              >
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
              <input
                className={input}
                name="publisher"
                defaultValue={guide?.publisher ?? ""}
                maxLength={200}
              />
            </label>
            <label className="block">
              Publication date
              <input
                className={input}
                name="publication_date"
                type="date"
                defaultValue={guide?.publication_date ?? ""}
              />
            </label>
            <label className="block">
              Status
              <select
                className={input}
                name="status"
                defaultValue={guide?.status ?? "draft"}
              >
                <option value="draft">Draft</option>
                <option value="archived">Archived</option>
              </select>
            </label>
          </>
        )}
        <label className="block">
          Description
          <textarea
            className={input}
            name="description"
            rows={3}
            maxLength={kind === "categories" ? 500 : 2000}
            defaultValue={category?.description ?? guide?.description ?? ""}
          />
        </label>
        <button
          className="rounded-lg bg-[#143b33] px-5 py-2 font-semibold text-white"
          type="submit"
        >
          {pending
            ? "Saving…"
            : category || guide
              ? "Save changes"
              : "Create record"}
        </button>
      </fieldset>
      <p
        role={state.ok ? "status" : "alert"}
        className={state.ok ? "text-[#143b33]" : "text-red-700"}
      >
        {state.message}
      </p>
      {kind === "categories" && category && !deleteState.ok && (
        <div className="pt-2">
          <button
            type="button"
            disabled={deletePending}
            onClick={() => {
              if (!confirmingDelete) {
                setConfirmingDelete(true);
                return;
              }
              const data = new FormData();
              data.set("id", category.id);
              void deleteAction(data);
            }}
            className="rounded-lg border border-red-700 px-5 py-2 font-semibold text-red-700 disabled:opacity-60"
          >
            {deletePending
              ? "Deleting…"
              : confirmingDelete
                ? "Tap again to permanently delete"
                : "Delete this category"}
          </button>
          {deleteState.message && (
            <p role="alert" className="mt-2 text-red-700">
              {deleteState.message}
            </p>
          )}
        </div>
      )}
    </form>
  );
}
