"use server";

import { revalidatePath } from "next/cache";
import { libraryRequest, type Guide } from "@/lib/library";

export type SaveState = { message: string; ok: boolean };
export type CreateGuideState = { message: string; ok: boolean; guide: Guide | null };
const value = (form: FormData, key: string) =>
  String(form.get(key) ?? "").trim();
const optional = (form: FormData, key: string) => value(form, key) || null;

export async function saveLibraryRecord(
  _previous: SaveState,
  form: FormData,
): Promise<SaveState> {
  const kind = value(form, "kind");
  const id = value(form, "id");
  if (
    !["categories", "guides"].includes(kind) ||
    (id && !/^[0-9a-f-]{36}$/i.test(id))
  )
    return { ok: false, message: "Invalid record. Reload the library." };
  const body =
    kind === "categories"
      ? {
          name: value(form, "name"),
          slug: value(form, "slug"),
          description: optional(form, "description"),
          sort_order: Number(value(form, "sort_order")),
          is_active: form.get("is_active") === "on",
        }
      : {
          title: value(form, "title"),
          description: optional(form, "description"),
          category_id: optional(form, "category_id"),
          publisher: optional(form, "publisher"),
          publication_date: optional(form, "publication_date"),
          status: value(form, "status") || "draft",
        };
  try {
    await libraryRequest(
      `${kind}${id ? `/${id}` : ""}`,
      id ? "PUT" : "POST",
      body,
    );
    revalidatePath("/library");
    revalidatePath("/");
    return {
      ok: true,
      message: id
        ? "Changes saved."
        : "Record created. You can find it in the list below.",
    };
  } catch (error) {
    return {
      ok: false,
      message:
        error instanceof Error && error.name === "Error"
          ? error.message
          : "Unable to save. Check your connection and try again.",
    };
  }
}

export async function createGuide(
  _previous: CreateGuideState,
  form: FormData,
): Promise<CreateGuideState> {
  try {
    const guide = await libraryRequest<Guide>("guides", "POST", {
      title: value(form, "title"),
      description: optional(form, "description"),
      category_id: optional(form, "category_id"),
      publisher: optional(form, "publisher"),
      publication_date: optional(form, "publication_date"),
      status: "draft",
    });
    revalidatePath("/library");
    revalidatePath("/");
    return { ok: true, message: "Guide created. Now upload its PDF below.", guide };
  } catch (error) {
    return {
      ok: false,
      guide: null,
      message:
        error instanceof Error && error.name === "Error"
          ? error.message
          : "Unable to save. Check your connection and try again.",
    };
  }
}

export async function deleteCategory(
  _previous: SaveState,
  form: FormData,
): Promise<SaveState> {
  const id = value(form, "id");
  if (!/^[0-9a-f-]{36}$/i.test(id))
    return { ok: false, message: "Invalid category. Reload the library." };
  try {
    await libraryRequest(`categories/${id}`, "DELETE");
    revalidatePath("/library");
    revalidatePath("/");
    return { ok: true, message: "Category deleted." };
  } catch (error) {
    return {
      ok: false,
      message:
        error instanceof Error && error.name === "Error"
          ? error.message
          : "Unable to delete. Check your connection and try again.",
    };
  }
}
