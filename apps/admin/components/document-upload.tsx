"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  beginUpload,
  renewUpload,
  finishUpload,
  type SourceDocument,
} from "@/app/library/documents/actions";

export function DocumentUpload({
  guideId,
  existing,
}: {
  guideId: string;
  existing?: SourceDocument;
}) {
  const router = useRouter();
  const [document, setDocument] = useState(existing);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [progress, setProgress] = useState(0);
  const fileInput = useRef<HTMLInputElement>(null);
  const titleInput = useRef<HTMLInputElement>(null);
  const request = useRef<XMLHttpRequest | null>(null);
  const finished = document?.processing_status === "uploaded";

  async function verify(id: string) {
    setMessage("Checking the uploaded PDF…");
    const result = await finishUpload(id);
    if (!result.document)
      throw new Error(
        result.error ??
          "Verification failed. Retry verification or upload again.",
      );
    setDocument(result.document);
    setMessage(
      "PDF uploaded. Open its document details to extract and review the content.",
    );
    router.refresh();
  }
  async function upload() {
    const file = fileInput.current?.files?.[0];
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
      setMessage("Choose a PDF file.");
      return;
    }
    if (
      document &&
      (file.size !== document.file_size ||
        file.name !== document.original_filename)
    ) {
      setMessage(
        "Choose the same filename and size as this pending upload, or create a new document.",
      );
      return;
    }
    setBusy(true);
    setProgress(0);
    setMessage("Preparing upload…");
    try {
      const result = document
        ? await renewUpload(document.id)
        : await beginUpload({
            guide_id: guideId,
            title: titleInput.current?.value.trim() || file.name,
            original_filename: file.name,
            file_size: file.size,
          });
      if (!result.ticket)
        throw new Error(result.error ?? "Cannot start upload.");
      const ticket = result.ticket;
      setDocument(ticket.document);
      setMessage("Uploading PDF…");
      await new Promise<void>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        request.current = xhr;
        xhr.open("PUT", ticket.upload_url);
        xhr.timeout = 600000;
        xhr.setRequestHeader("Content-Type", "application/pdf");
        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable)
            setProgress(Math.round((event.loaded / event.total) * 100));
        };
        xhr.onload = () =>
          xhr.status >= 200 && xhr.status < 300
            ? resolve()
            : reject(
                new Error("Upload rejected. Retry to get a fresh upload link."),
              );
        xhr.onerror = () =>
          reject(
            new Error(
              "Upload failed. Check your connection and the bucket CORS settings, then retry.",
            ),
          );
        xhr.ontimeout = () =>
          reject(new Error("Upload timed out. Please retry."));
        xhr.onabort = () =>
          reject(
            new Error("Upload cancelled. You can retry this document later."),
          );
        xhr.send(file);
      });
      request.current = null;
      await verify(ticket.document.id);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Upload failed.");
    } finally {
      request.current = null;
      setBusy(false);
    }
  }
  async function retryVerification() {
    if (!document) return;
    setBusy(true);
    try {
      await verify(document.id);
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Verification failed.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section
      className="my-5 space-y-3 rounded-xl border p-4"
      aria-label="PDF upload"
    >
      <h3 className="font-semibold">
        {finished
          ? "PDF saved"
          : document
            ? "Resume PDF upload"
            : "Upload a PDF"}
      </h3>
      {!finished && (
        <>
          {!document && (
            <label className="block">
              Document title (optional)
              <input
                ref={titleInput}
                maxLength={200}
                disabled={busy}
                className="mt-1 block w-full rounded border p-2"
              />
            </label>
          )}
          {document && (
            <p className="text-sm">
              {document.original_filename} ·{" "}
              {document.file_size.toLocaleString()} bytes
            </p>
          )}
          <label className="block">
            PDF file
            <input
              ref={fileInput}
              type="file"
              accept=".pdf,application/pdf"
              disabled={busy}
              className="mt-2 block max-w-full"
            />
          </label>
          <div className="flex flex-wrap gap-3">
            <button
              disabled={busy}
              onClick={upload}
              className="rounded bg-[#143b33] px-4 py-2 text-white disabled:opacity-50"
            >
              {busy ? "Working…" : document ? "Upload again" : "Upload PDF"}
            </button>
            {document && (
              <button
                disabled={busy}
                onClick={retryVerification}
                className="underline disabled:opacity-50"
              >
                Retry verification
              </button>
            )}
            {busy && (
              <button
                onClick={() => request.current?.abort()}
                className="underline"
              >
                Cancel transfer
              </button>
            )}
          </div>
          {busy && (
            <progress
              value={progress}
              max={100}
              aria-label="PDF upload progress"
              className="w-full"
            />
          )}
        </>
      )}
      <p role="status">{message}</p>
    </section>
  );
}
