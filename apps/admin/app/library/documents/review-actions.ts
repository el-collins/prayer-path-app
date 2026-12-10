"use server";
import { revalidatePath } from "next/cache";
import { libraryRequest } from "@/lib/library";

export type ReviewState = { ok: boolean; message: string };
function id(value: FormDataEntryValue | null) {
  const result = String(value ?? "");
  if (!/^[a-f0-9-]{36}$/i.test(result))
    throw new Error("Invalid record. Reload the page.");
  return result;
}
export async function reviewAction(
  _state: ReviewState,
  form: FormData,
): Promise<ReviewState> {
  try {
    const action = String(form.get("action"));
    if (action === "point") {
      await libraryRequest(`points/${id(form.get("id"))}`, "PUT", {
        version: Number(form.get("version")),
        approved_display_text: String(form.get("text") ?? ""),
        scripture_references: String(form.get("scriptures") ?? "")
          .split("\n")
          .map((s) => s.trim())
          .filter(Boolean),
        category_id: form.get("category_id") || null,
        review_status: String(form.get("status")),
        review_note: String(form.get("note") ?? "") || null,
      });
    } else if (action === "create") {
      await libraryRequest(`pages/${id(form.get("id"))}/points`, "POST", {
        original_source_text: String(form.get("text") ?? ""),
      });
    } else if (action === "publish") {
      await libraryRequest(`guides/${id(form.get("id"))}/publication`, "POST", {
        published: form.get("published") === "true",
      });
    } else throw new Error("Unknown action.");
    revalidatePath("/library");
    revalidatePath("/library/documents/[id]/review", "page");
    return { ok: true, message: "Saved." };
  } catch (error) {
    return {
      ok: false,
      message: error instanceof Error ? error.message : "Unable to save.",
    };
  }
}
export async function processDocument(
  idValue: string,
  kind: "extract" | "identify",
) {
  try {
    if (!["extract", "identify"].includes(kind))
      throw new Error("Invalid processing action.");
    await libraryRequest(`documents/${id(idValue)}/process/${kind}`, "POST");
    revalidatePath(`/library/documents/${idValue}`);
    return { error: null };
  } catch (error) {
    return {
      error:
        error instanceof Error ? error.message : "Unable to queue processing.",
    };
  }
}
