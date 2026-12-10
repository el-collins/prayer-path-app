# Phase 3 — extraction, review and publication

Status: implemented locally; live acceptance checks remain pending. The owner
chose to defer the AI provider decision. No vendor account, credentials, or paid
AI calls were used.

## Implemented in the requested order

1. **Page-aware extraction:** PyMuPDF extracts text with original page numbers,
   including blank pages. Original PDFs stay unchanged. Page count, per-page text,
   total text, download size and processing time are bounded. Encrypted and invalid
   PDFs fail with actionable messages. Native PDF work runs in a separate process.
2. **OCR fallback:** sparse/damaged text with images or vector content triggers
   OCRmyPDF/Tesseract on a temporary single-page copy. English is the default.
   Low-quality output is flagged for human review. Blank pages are retained.
3. **Prayer identification:** typed provider interface and optional JSON HTTP
   gateway adapter. Response schemas limit point counts, text lengths and references.
   Source wording and scripture references must occur literally in the supplied
   page (whitespace-insensitive since Phase 8 — see note below); invented
   content and duplicate points are rejected. Pages are attributed
   by the backend, not trusted from AI output. Provider/model/prompt version,
   confidence, timestamp and job ID are recorded. AI-identified results are
   approved automatically on creation (changed in Phase 8 — see note below);
   points added manually on the review screen still begin as drafts.
4. **Review workspace:** one source page at a time, source text alongside prayer
   points, original-PDF download, manual draft creation, editable display wording,
   categories and scripture references, notes, approve/reject/save-draft actions.
   Original wording is immutable. Version checks reject stale concurrent edits.
5. **Publication:** explicitly publish/unpublish guides. Publishing requires at
   least one approved prayer. Authenticated member APIs expose only approved
   points in published guides, with source document/page attribution. Draft,
   rejected and unpublished content stays unavailable to members.

## Jobs and persistence

Migration `0004_extraction_review` adds `source_document_pages`, `extraction_jobs`
and `source_prayer_points`. Upload status is still stored separately from the
processing jobs; a document's original remains downloadable during processing.

Jobs are durable in PostgreSQL. Redis/Celery dispatch carries a job ID and attempt
token. Repeated clicks reuse an active/completed job; stale queued messages cannot
run a newer attempt. A run token fences writes from superseded workers. Failed
AI identification resumes at unfinished pages; successful pages and reviewed
points remain unchanged. As of Phase 8, AI-identified points are approved on
creation; see the note below.

The document details screen polls status every five seconds while active. Jobs
continue when the page closes. Queue failures are recorded and can be retried.
A crashed/stalled worker can be retried after its lease expires: initially 15
minutes, then three minutes between AI pages. There is no automatic periodic
recovery dispatcher yet; the administrator uses the retry action. Completed
extraction is not destructively rerun. Upload a new document for a new edition.

## Setup

Existing Firebase and R2 setup still applies. Preserve current environment files.
The root `.env.example` now includes:

```env
EXTRACTION_MAX_PAGES=100
OCR_LANGUAGE=eng
AI_PROVIDER=
AI_MODEL=
AI_API_KEY=
AI_EXTRACTION_ENDPOINT=
```

Install Python dependencies, migrate, then rebuild/restart the API and worker:

```powershell
uv sync --locked --project backend
Push-Location backend
uv run alembic upgrade head
Pop-Location
```

For Docker, rebuild `api` and `worker`, then run
`docker compose run --rm api alembic upgrade head`. The backend Docker image now
installs Tesseract English, Ghostscript and qpdf; OCRmyPDF is in the Python lockfile.
For host-run OCR, those external binaries must be installed and on PATH. Additional
OCR languages require their matching Tesseract language packs.

In the admin dashboard: **Library → Documents → document → Extract text**. Once
finished, open **Review extracted pages**. You can add exact source passages as
drafts without any AI configuration; those still need approval. AI-identified
points are approved automatically (see Phase 8 note below) — publish the guide
from the library once extraction finishes. Programme creation itself remains
Phase 4 work.

> **Changed in Phase 8** — an admin reported that approving extracted points
> one by one (potentially 100+ per guide) was unworkable at the volume they
> actually upload: multiple full guideline PDFs at once, each meant to go
> live as soon as it's extracted, not reviewed point-by-point first. The
> per-point approval gate above was the original design (catch OCR/AI
> mistakes before members see them), but it didn't fit that workflow, so by
> the admin's explicit choice it's now opt-out instead of opt-in:
> `SourcePrayerPoint` rows created by AI identification
> (`backend/app/services/extraction/jobs.py`) are now inserted with
> `review_status="approved"` directly, so they're publishable — and visible
> to members once the guide is published — the moment extraction finishes.
> Manually-added points (via the review screen's "add a draft" form, or the
> `POST /admin/pages/{page_id}/points` endpoint directly) are unaffected and
> still default to `"draft"`. The review screen (`/library/documents/{id}/review`)
> is still fully functional and now doubles as a spot-check tool: an admin
> can open it after extraction, skim the AI output (`review_note` and
> `confidence` are still recorded per point), and reject or rewrite anything
> wrong — that `PUT /admin/points/{id}` flow is unchanged. The risk this
> accepts: a bad OCR line or hallucinated-sounding wording (though source
> text itself is still validated against the page, see §3 above) can be
> live to members until someone notices and rejects it, rather than being
> blocked up front.
>
> A second, related complaint from the same admin: extraction and
> identification were two separate manual clicks ("Extract text / retry",
> then wait, then "Identify prayers / retry"), with no indication of what
> the second button actually did differently from the first — in practice
> an admin always wants both to run back to back, never just one. Identify
> now auto-chains after extract: `queue_identification()` in
> `backend/app/services/extraction/jobs.py` runs right after an "extract"
> job completes, and queues + dispatches an "identify" job for the same
> document automatically — but only if an AI adapter is actually configured
> (`get_identifier()` succeeds); if it isn't, this is a silent no-op, so a
> text/OCR-and-manual-drafts-only deployment behaves exactly as before. The
> "Identify prayers / retry" button in the admin UI still exists and still
> works manually — it's needed to retry a failed/stalled identify job, or to
> run it later if AI wasn't configured at extraction time — but an admin no
> longer has to click it as a matter of routine.
>
> A third issue found running identification for real against a self-hosted
> Ollama model: pages kept failing with "Identification contained text
> absent from its source page" — the literal-match safety check in
> `validate_identification()` (`backend/app/services/extraction/identifier.py`)
> rejecting the model's output outright. The model wasn't inventing
> wording — it was reliably collapsing the page's line breaks and
> run-together spacing when asked to quote text back (a normal
> tokenization/formatting quirk of small/self-hosted models, seen even at
> `temperature: 0`), which broke a byte-exact substring match on
> whitespace alone. The check is now whitespace-insensitive
> (`normalize_whitespace()`): every word of a claimed prayer point must
> still appear, in the same order, as a contiguous span of the actual page
> — that part of the guarantee (no invented wording) is unchanged — but
> differences in spaces/line breaks between the page and the model's quote
> no longer fail a page that's otherwise faithful.

## Deferred AI provider selection

Leaving the AI fields blank is supported. Text/OCR and manual review remain usable;
**Identify prayers** returns an explicit setup message. There is no fake provider
or production fallback that fabricates prayer points.

`PrayerIdentifier` is the seam for a future chosen provider. `json_http` is an
optional provider-neutral gateway contract, **not** a native OpenAI/Anthropic/etc.
API URL. If using a gateway, set `AI_PROVIDER=json_http`, an HTTPS
`AI_EXTRACTION_ENDPOINT`, its server-side bearer key, and `AI_MODEL`.

The gateway receives JSON with `model`, `prompt_version`, `instruction`,
`page_number`, `source_text`, and `response_schema`. It must return HTTP 200 with:

```json
{
  "items": [
    {
      "source_text": "An exact substring of the supplied page",
      "scripture_references": [],
      "confidence": 0.9,
      "review_note": null
    }
  ]
}
```

Use `{"items": []}` for pages without prayers. Do not send extra fields. Source
passages must preserve line breaks. References must be literal page substrings;
admins can correct them during review. Scripture verse text is not invented or
fetched. Choosing a vendor later requires implementing/testing its adapter or
providing this gateway; filling a vendor key alone does not enable identification.

## Verification

- 63 backend tests passed; live PostgreSQL/Redis/worker tests remain skipped.
- Real text-PDF tests cover page numbers, blank pages, encrypted/malformed input,
  page limits and the isolated extraction subprocess.
- Tests cover OCR fallback routing using a controlled OCR replacement, exact-source
  validation, fabricated references, duplicate prevention, retries, stale attempts,
  queue failures, approval/version checks and publication visibility.
- A real raster-PDF OCR integration test and Linux CI step were added. This local
  Windows session has no Tesseract binary, so that test remains unrun here.
- All migrations upgrade/downgrade on SQLite and match model metadata. Offline
  PostgreSQL migration SQL generation passed; live PostgreSQL remains unverified.
- Backend mypy passed for 32 source files. Admin ESLint passed. Frontend type checks
  still report the missing `@prayerpath/auth` workspace installation and a dependent
  callback type; production build and browser interaction are not verified.
- JavaScript dependency installation is still blocked by registry EACCES in this
  session. Run `npm install` in the owner's terminal to refresh the stale lockfile.

To run the OCR test in an environment with the external tools:

```powershell
$env:RUN_OCR_TESTS = '1'
uv run --project backend pytest backend/tests/test_ocr_integration.py
Remove-Item Env:RUN_OCR_TESTS
```

## Acceptance still required

Run a real Firebase admin session through private R2 upload, worker extraction of
text and scanned PDFs, review, publication, and member visibility. Test worker
restarts and concurrent review against PostgreSQL. Choose and verify an AI provider
before claiming automatic identification works against a live service. Run frontend
builds and browser tests. CI configuration is written but has not run remotely.

OCR detection is heuristic; mixed-layout PDFs may need manual inspection. Points
are identified within individual pages; cross-page passages need review rather
than automatic merging. The review UI shows extracted text and an original-PDF
attachment download, not an embedded PDF preview. Production rate limits,
monitoring and retention remain release-hardening work.

References: [PyMuPDF text extraction](https://pymupdf.readthedocs.io/en/latest/recipes-text.html),
[OCRmyPDF processing controls](https://ocrmypdf.readthedocs.io/en/stable/advanced.html).
