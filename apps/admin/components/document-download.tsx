"use client";
import { useState } from "react";
import { downloadDocument } from "@/app/library/documents/actions";

export function DocumentDownload({ id }: { id: string }) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function download() {
    setBusy(true);
    setMessage("");
    try {
      const result = await downloadDocument(id);
      if (result.url) window.location.assign(result.url);
      else setMessage(result.error ?? "Cannot download document.");
    } catch {
      setMessage("Connection interrupted. Please retry the download.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div>
      <button
        onClick={download}
        disabled={busy}
        className="rounded bg-[#143b33] px-4 py-2 text-white disabled:opacity-50"
      >
        {busy ? "Preparing…" : "Download original PDF"}
      </button>
      <p role="alert">{message}</p>
    </div>
  );
}
