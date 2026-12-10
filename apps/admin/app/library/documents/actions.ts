"use server";

import { revalidatePath } from "next/cache";
import { libraryRequest } from "@/lib/library";

export type SourceDocument = {
  id: string;
  guide_id: string;
  title: string;
  original_filename: string;
  file_size: number;
  mime_type: string;
  processing_status: string;
  created_at: string;
  updated_at: string;
};
export type UploadTicket = {
  document: SourceDocument;
  upload_url: string;
  expires_in: number;
};
function documentPath(id: string) {
  if (!/^[a-f0-9-]{36}$/i.test(id)) throw new Error("Invalid document.");
  return `documents/${id}`;
}
export async function beginUpload(payload: {
  guide_id: string;
  title: string;
  original_filename: string;
  file_size: number;
}) {
  try {
    const ticket = await libraryRequest<UploadTicket>(
      "documents/upload-url",
      "POST",
      payload,
    );
    revalidatePath("/library/documents");
    return { ticket, error: null };
  } catch (error) {
    return {
      ticket: null,
      error: error instanceof Error ? error.message : "Cannot start upload.",
    };
  }
}
export async function renewUpload(id: string) {
  try {
    return {
      ticket: await libraryRequest<UploadTicket>(
        `${documentPath(id)}/upload-url`,
        "POST",
      ),
      error: null,
    };
  } catch (error) {
    return {
      ticket: null,
      error: error instanceof Error ? error.message : "Cannot renew upload.",
    };
  }
}
export async function finishUpload(id: string) {
  try {
    const document = await libraryRequest<SourceDocument>(
      `${documentPath(id)}/complete-upload`,
      "POST",
    );
    revalidatePath("/library/documents");
    revalidatePath(`/library/documents/${id}`);
    return { document, error: null };
  } catch (error) {
    return {
      document: null,
      error: error instanceof Error ? error.message : "Cannot verify upload.",
    };
  }
}
export async function downloadDocument(id: string) {
  try {
    const ticket = await libraryRequest<{ download_url: string }>(
      `${documentPath(id)}/download-url`,
      "POST",
    );
    return { url: ticket.download_url, error: null };
  } catch (error) {
    return {
      url: null,
      error:
        error instanceof Error ? error.message : "Cannot download document.",
    };
  }
}
