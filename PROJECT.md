# PrayerPath --- Product & Engineering Specification

**Owner amendments (2026-12-08):** The product is named **PrayerPath**
(original working title: Kingdom Prayers). Add an installable member PWA
using the Expo web app alongside the native app. Android distribution is
planned through a directly downloadable APK; iPhone users should be able
to install the PWA from the browser without an App Store release. Keep
the Next.js administration dashboard separate. Phase 0 includes the PWA
manifest, icons and a basic offline page; offline programme reading is
not part of the Phase 0 acceptance criteria.

**Document purpose:** Implementation blueprint for Codex\
**Project type:** AI-assisted prayer programme platform\
**Status:** Initial product and technical specification\
**Primary clients:** Mobile application and web-based administration
dashboard

------------------------------------------------------------------------

## 1. Product overview

PrayerPath enables users to create, organize, read, track, save and
export structured prayer programmes using approved intercessory prayer
resources uploaded and managed by administrators.

The platform has two main experiences:

1.  **Mobile application:** Used by members to create prayer programmes,
    read daily prayer points, track progress, revisit saved programmes
    and export programme content.
2.  **Admin dashboard:** Used by authorized administrators to upload
    source documents, process PDFs, review extracted prayer points,
    manage prayer guides and maintain the approved prayer library.

The system must preserve the distinction between: - Original prayer
points extracted from administrator-provided source material. -
AI-generated prayer points created from approved source material or
user-selected topics. - Hybrid programmes containing both original and
AI-generated content.

The original source wording must never be silently rewritten. Every
prayer point must retain traceable source information where applicable.

### 1.1 Product principles

-   Source-first: uploaded and approved source material is the
    foundation of the prayer library.
-   Traceability: every source-derived prayer point must retain its
    document and page provenance.
-   User control: users choose programme length, prayer points per day,
    source guides and arrangement mode.
-   No silent reshuffling: opening an existing programme or day must
    never change its content.
-   Reliable background processing: document processing and long
    programme generation must continue if a user closes the app.
-   Honest AI labelling: AI-generated content must be identifiable as
    AI-generated.
-   Resumability: failed jobs must be retryable without duplicating
    completed work.
-   Exportability: users can export the entire programme or selected
    days.
-   Mobile-first reading experience: daily prayer reading should be
    simple, clear and distraction-free.

------------------------------------------------------------------------

## 2. Scope and release approach

The architecture should support all three programme generation modes.
The original compilation mode is the default and should be implemented
first in the build sequence because it establishes the source library,
provenance model and programme structure. AI-assisted and hybrid modes
should be implemented on the same foundation rather than requiring a
redesign.

### 2.1 Programme generation modes

#### A. Original prayer compilation

The system selects approved prayer points from the guides selected by
the user and arranges them into a programme.

Requirements: - Preserve the approved source wording exactly. - Preserve
source guide, source document and page attribution. - Preserve scripture
references and associated scripture text where available. - Do not call
an LLM merely to select or shuffle existing approved points. - Prevent
duplicate prayer points within the same programme unless an
administrator explicitly permits repetition in a future feature.

#### B. AI-assisted prayer generation

The system generates new prayer points using selected approved guides
and, where applicable, a topic or category supplied by the user.

Requirements: - Clearly label generated content as AI-generated. - Do
not present generated text as an exact quotation from a source
document. - Retain references to the source guides and source prayer
points used as context. - Preserve scripture references accurately; do
not fabricate references or verse text. - Store the generation
model/provider and prompt-template version for auditability. - Include
an appropriate content review and safety layer before making generated
content available.

#### C. Hybrid generation

The system combines original approved prayer points with AI-generated
prayer points.

Requirements: - Each prayer point must carry its own content type. - The
reader and exports must visually distinguish original and AI-generated
content. - The programme should preserve the original wording of
source-derived points. - Users should be able to identify the source of
each original point.

### 2.2 Initial release priorities

**Foundation / MVP** - Authentication and user profiles. - Admin roles
and protected dashboard. - PDF upload and source-document management. -
Text extraction and OCR fallback. - AI-assisted extraction of prayer
points and scripture references. - Admin review, editing and approval
workflow. - Approved prayer library with categories and source
attribution. - Original prayer compilation. - Programme creation and
programme overview. - Daily reader and completion tracking. - Background
jobs and retry handling. - PDF and DOCX export. - Saved programme
history.

**Next implementation increment** - AI-assisted generation. - Hybrid
generation. - Advanced distribution controls and generation previews. -
More detailed analytics and admin audit views.

The database and API contracts should support all three modes from the
beginning, even if some screens or generation features are released in
stages.

------------------------------------------------------------------------

## 3. Users and permissions

### 3.1 Roles

-   **User:** Creates and manages their own programmes, reads daily
    content, tracks completion and exports their own programmes.
-   **Admin:** Manages source documents, guides, extracted prayer points
    and categories.
-   **Superadmin:** Manages administrators, system-wide settings and
    sensitive administrative actions.

A user must never be able to access another user's private programmes by
changing an ID in an API request.

### 3.2 Authentication recommendation

Use **Firebase Authentication** for the initial implementation to
provide a shared authentication system across Expo and Next.js.

Expected flow: 1. Mobile or web client authenticates with Firebase. 2.
Client obtains a Firebase ID token. 3. Client sends the token as a
Bearer token to FastAPI. 4. FastAPI verifies the token using the
Firebase Admin SDK. 5. FastAPI resolves the internal user record and
role. 6. Every protected endpoint enforces ownership and role
authorization.

Do not trust role values supplied by the client. Admin privileges must
be stored and verified server-side. Use custom claims only as an
additional mechanism if they are kept synchronized with the
authoritative backend role.

Keep authentication behind a small backend abstraction so another
provider can be introduced later without rewriting business logic.

------------------------------------------------------------------------

## 4. Technology stack

### 4.1 Mobile application

-   React Native
-   Expo
-   TypeScript
-   NativeWind
-   Expo Router
-   TanStack Query for server state and caching
-   Zustand for lightweight local UI state where needed
-   React Hook Form and Zod for forms and client-side validation
-   Expo SecureStore for sensitive local token/session data when
    applicable
-   Expo Notifications only if reminders are introduced in a later phase

### 4.2 Admin dashboard

-   Next.js with App Router
-   TypeScript
-   Tailwind CSS
-   shadcn/ui
-   TanStack Query where useful for API state
-   React Hook Form
-   Zod
-   Server-side route protection plus backend authorization

### 4.3 Backend

-   Python
-   FastAPI
-   Pydantic
-   SQLAlchemy 2.x
-   Alembic migrations
-   HTTPX for outbound HTTP requests
-   Firebase Admin SDK for token verification
-   Pytest

### 4.4 Data, jobs and storage

-   PostgreSQL as the primary relational database.
-   Redis as the Celery broker and optional result backend.
-   Celery for asynchronous jobs.
-   Flower for monitoring Celery workers.
-   Cloudflare R2 for private source documents and generated export
    files.
-   S3-compatible Python SDK for R2 integration.

Use PostgreSQL in all production-like environments. SQLite may be used
for isolated unit tests where appropriate, but it is not the production
database.

### 4.5 Document processing

-   PyMuPDF for PDF text extraction and page-level metadata.
-   OCRmyPDF and Tesseract as OCR fallback for scanned PDFs.
-   Preserve the original uploaded PDF in R2.
-   Do not require conversion of every PDF into Markdown.
-   Optionally produce a normalized text or Markdown preview for
    debugging and administrator inspection.
-   Store the final approved prayer points as structured PostgreSQL
    records.

### 4.6 Export generation

-   ReportLab for PDF generation.
-   python-docx for Word DOCX generation.
-   Store generated files in private R2 storage.
-   Use short-lived presigned download URLs.

### 4.7 Development and operations

-   Docker and Docker Compose.
-   GitHub Actions for linting, tests and build checks.
-   Structured application logging.
-   Sentry or an equivalent error-monitoring service can be added for
    production.
-   Environment-based configuration; never commit secrets.

------------------------------------------------------------------------

## 5. High-level architecture

``` text
                    +---------------------------+
                    |       Mobile App          |
                    | React Native / Expo       |
                    +-------------+-------------+
                                  |
                                  |
                    +-------------v-------------+
                    |       FastAPI API         |
                    | Auth, validation, rules   |
                    +---+-----------+-----------+
                        |           |
             +----------+           +------------------+
             |                                         |
   +---------v----------+                    +---------v---------+
   |    PostgreSQL      |                    |   Redis           |
   | Users, guides,     |                    | Celery broker     |
   | points, programmes |                    +---------+---------+
   +--------------------+                              |
                                                       |
                                             +---------v---------+
                                             |   Celery Workers  |
                                             | PDF/OCR, AI,      |
                                             | generation, export|
                                             +---+-----------+---+
                                                 |           |
                                      +----------+           +----------+
                                      |                                 |
                            +---------v---------+             +---------v------+
                            | Cloudflare R2     |             | LLM Provider   |
                            | PDFs and exports  |             | abstraction    |
                            +-------------------+             +----------------+

                    +---------------------------+
                    |      Admin Dashboard     |
                    | Next.js / TypeScript     |
                    +-------------+-------------+
                                  |
                                  +------ FastAPI API
```

### 5.1 Service responsibilities

**FastAPI** - Authentication and authorization. - Request validation. -
User and programme management. - Source library management. - Job
creation and status endpoints. - Programme planning and orchestration. -
Download authorization. - API-level audit events.

**Celery workers** - PDF text extraction. - OCR processing. -
AI-assisted prayer extraction. - Programme batch generation. - PDF and
DOCX export generation. - Cleanup and maintenance jobs.

**PostgreSQL** - Canonical structured application data. - Programme
plans and snapshots. - Job records and processing states. - User
progress and audit information.

**Cloudflare R2** - Original uploaded PDFs. - Optional extracted preview
files. - Generated PDF and DOCX exports. - Any future attachments.

**Redis** - Celery task broker. - Optional short-lived caching and
coordination. - Do not use Redis as the permanent source of truth for
programme or job state.

------------------------------------------------------------------------

## 6. Document ingestion pipeline

The administrator uploads official prayer resources. The platform
processes each document once and stores the resulting approved prayer
points in the library. User programme generation must not repeatedly
send entire PDFs to an LLM.

### 6.1 Ingestion workflow

1.  Admin creates or selects a prayer guide.
2.  Admin uploads a PDF.
3.  Backend validates file type, file size and upload authorization.
4.  Backend creates a source-document record with status `uploaded`.
5.  Original PDF is stored in private R2 storage.
6.  Backend queues a document-processing job.
7.  Worker downloads the PDF securely and extracts text using PyMuPDF.
8.  Worker determines whether text extraction is sufficient.
9.  If the document is scanned or extraction quality is poor, worker
    runs OCRmyPDF/Tesseract.
10. Worker normalizes extracted text into page-aware text segments.
11. AI extraction identifies prayer points, scripture references,
    categories and other structured fields.
12. Results are stored as draft prayer points.
13. Admin reviews, edits, rejects or approves each extracted point.
14. Approved points become available to programme generation.

### 6.2 Important extraction rules

-   Keep the original PDF unchanged.
-   Record the original page number for each extracted point.
-   Preserve paragraph and heading context where possible.
-   Never assume one PDF page equals one prayer point.
-   An extracted point may span multiple lines or paragraphs.
-   AI extraction output must be validated against a strict Pydantic
    schema.
-   Failed or uncertain extractions must be flagged for admin review,
    not silently approved.
-   Preserve the exact extracted source wording in a dedicated field.
-   Admin edits should be stored separately from the original extraction
    where practical.
-   Record extraction provider, model, prompt version, processing
    timestamp and errors.

### 6.3 Source-document states

-   `uploaded`
-   `queued`
-   `extracting`
-   `ocr_processing`
-   `ai_extracting`
-   `awaiting_review`
-   `approved`
-   `failed`
-   `archived`

A document may contain draft, approved and rejected prayer points
simultaneously. Document-level approval should not automatically approve
every extracted point unless an explicit bulk-approval action is used.

### 6.4 Extraction output schema

An extraction result should resemble:

``` json
{
  "items": [
    {
      "source_text": "The exact prayer point extracted from the source.",
      "category": "church_growth",
      "scripture_references": ["Acts 2:47"],
      "source_page": 4,
      "confidence": 0.94,
      "review_note": null
    }
  ]
}
```

This is an illustrative schema. Implement strict validation and allow
multiple scripture references. The model must not invent page numbers:
page attribution should be assigned or verified by the extraction
pipeline using the page segments supplied to the model.

### 6.5 OCR and extraction quality

-   First attempt normal text extraction.
-   Measure whether the extracted text is usable.
-   Run OCR only when required.
-   Store processing diagnostics, such as page count, extracted
    character count and OCR status.
-   Do not treat OCR output as authoritative without human review.
-   Handle password-protected, malformed, unusually large and
    unsupported PDFs gracefully.
-   Apply file-size, page-count and processing-time limits.

------------------------------------------------------------------------

## 7. Prayer library and content model

### 7.1 Prayer guide

A guide groups source documents or prayer resources under a recognizable
title and category.

Possible fields: - Title - Description - Category - Publisher or
organization - Publication date, if known - Status: draft, published,
archived - Created by - Created at / updated at

A guide may contain multiple source documents or editions.

### 7.2 Prayer point

Each prayer point should contain: - Original source text. - Optional
admin-approved display text. - Category. - Scripture references. -
Optional verse text and translation. - Source document ID. - Source page
number. - Review status. - Extraction confidence and metadata. -
Created/updated timestamps. - Version information.

Do not overwrite the original extracted wording when an admin edits a
point. Preserve the original and store the approved display wording
separately. If no edit is made, the approved display wording can equal
the original wording.

### 7.3 Scripture handling

Store scripture references separately from prayer-point text.

Recommended scripture fields: - Book - Chapter - Start verse - Optional
end verse - Translation identifier - Verse text, if licensed and
supplied through an approved source - Source/provider metadata

Do not fabricate scripture text. If verse text is unavailable or its
usage rights are unclear, show the reference only.

### 7.4 Categories

Use a managed category table rather than hardcoding every category in
the client.

Initial illustrative categories: - New converts - Church members -
Soul-winning outreaches - Church growth - Word and services - Fellowship
groups - Leadership and ministers - Missions and evangelism - Families
and communities - General intercession

Admins should be able to add, rename, deactivate and order categories.
Renaming a category must not break historical programme snapshots.

------------------------------------------------------------------------

## 8. Programme creation experience

The create-programme screen should be clear and avoid unnecessary
settings.

### 8.1 Required user inputs

-   Programme name.
-   Number of days.
-   Number of prayer points per day.
-   One or more prayer guides.
-   Arrangement strategy.
-   Generation mode.

### 8.2 Suggested day options

Offer common options such as: - 1 day - 5 days - 10 days - 15 days - 21
days - 30 days

Allow custom duration within a configurable maximum if desired.

### 8.3 Suggested prayer-point options

Offer: - 3 - 5 - 6 - 8 - 10

Allow a configurable maximum to prevent unreasonable generation
requests.

### 8.4 Arrangement strategies

**Random mix** - Randomly select eligible points from all selected
guides. - Avoid duplicates within the programme. - Persist the chosen
seed and selected point IDs so the result can be reproduced.

**Balanced distribution** - Aim to distribute selected guides and
categories fairly across programme days. - Avoid assigning all points
from one guide to the same day unless unavoidable. - Account for how
many approved points are available in each selected guide. - If the
requested programme cannot be filled without repetition, explain the
shortage and ask the user to reduce the requested number of points,
select more guides or permit repetition in a future explicitly supported
setting.

Do not claim perfect balance when the selected source library does not
contain enough eligible content.

### 8.5 Generation modes

-   Original compilation --- default.
-   AI-assisted.
-   Hybrid.

Explain the distinction in the interface before generation. In
AI-assisted and hybrid modes, display an AI-generated label on generated
items.

### 8.6 Do not require prayer duration

Prayer duration is not part of the required programme creation form. It
may be considered as a future optional feature, but do not build it into
the initial form or generation logic.

------------------------------------------------------------------------

## 9. Programme planning and batch generation

A 30-day programme should be one persistent programme, not 30 separate
programmes. However, the system should not generate all 30 days in one
large LLM request.

Separate **programme planning** from **content generation**.

### 9.1 Planning phase

When a user creates a programme: 1. Validate all requested settings. 2.
Check source availability and approval status. 3. Calculate the total
required number of points. 4. Select or allocate source prayer points
across all days according to the chosen strategy. 5. Persist the
complete plan and its random seed. 6. Create all programme-day records.
7. Mark days as pending or ready according to their generation state. 8.
Queue the first content batch.

For source-only programmes, the plan can contain the exact selected
points immediately. The first batch can then materialize the day
snapshots and mark them ready. Do not use an LLM for simple selection
and arrangement.

For AI-assisted and hybrid programmes, persist the source allocation and
generation instructions before queuing content batches.

### 9.2 Batch size

Recommended default: **5 days per batch**.

Allow the backend to support a configurable batch size, such as 5 or 10
days. Do not send the entire 30-day programme to an LLM in one call.

Example: - User creates a 30-day programme. - Backend plans all 30
days. - First five days are generated immediately. - Remaining days
remain pending. - When the user has two ready days remaining, the app
can prompt or automatically queue the next batch, depending on user
settings. - User can also manually select "Generate next 5 days".

The app should show the full 30-day programme from the start, including
pending days.

### 9.3 Day states

-   `pending`
-   `queued`
-   `generating`
-   `ready`
-   `failed`

Completed status should be tracked separately from content-generation
status. A day can be `ready` and `completed`, or `ready` and
`not completed`.

### 9.4 Batch job reliability

-   Jobs must be idempotent.
-   Store job IDs and batch ranges.
-   Retry only failed work.
-   Never duplicate programme prayers on retry.
-   Save successful day results before moving to the next day.
-   Use database transactions for related writes.
-   Use bounded retries with exponential backoff for transient failures.
-   Distinguish transient failures from permanent validation or content
    failures.
-   Provide an explicit failed state and a retry action.
-   Do not rely on the mobile app remaining open.
-   Persist progress in PostgreSQL.
-   Keep the authoritative job state in the database, not only in Redis.

### 9.5 Regeneration and reshuffling

Regeneration must be an explicit user action.

-   Opening a programme must never reshuffle it.
-   Opening a day must never reshuffle it.
-   A user may request regeneration of a pending or failed batch.
-   Replacing already-ready content must require confirmation.
-   Preserve the previous version or record an audit event before
    replacing content.
-   Do not change completed days silently.
-   A regenerated programme should have a new plan/version identifier.

------------------------------------------------------------------------

## 10. Programme overview and daily reader

### 10.1 Programme overview

Display: - Programme name. - Total days. - Prayer points per day. -
Overall completion progress. - Ready, pending, generating and failed day
counts. - A list/grid of all days. - Day state and completion state. -
Continue reading action. - Generate next batch action when applicable. -
Export action.

All days should be visible from the beginning, including pending days.

### 10.2 Daily reader

Display: - Programme name. - Day number and total days. - Current prayer
number and total prayers for that day. - Prayer text. - Scripture
reference. - Scripture text only when available and permitted. - Source
label for original content. - AI-generated label for generated
content. - Navigation to previous/next prayer or day. - Mark day as
completed action.

Reading must not mutate or regenerate content.

### 10.3 Completion tracking

-   A user can mark a day complete.
-   Completion should be reversible.
-   Store completion timestamp.
-   Progress should be calculated from completed ready days divided by
    total programme days, with pending days clearly distinguished.
-   Do not mark a day complete automatically merely because it was
    opened.
-   Consider optional per-prayer completion in a later version;
    day-level completion is sufficient for the first implementation.

### 10.4 Programme history

Users should be able to: - View their saved programmes. - Reopen a
programme. - See its original configuration. - See its current
progress. - Export it again. - Archive or delete it according to product
policy.

Deleting a programme must not delete shared source prayer points or
source documents.

------------------------------------------------------------------------

## 11. Export system

Support: - PDF export. - Word DOCX export. - Entire programme export. -
Selected-day export.

### 11.1 Export content

Include: - Programme title. - Programme settings or a concise cover
section. - Day headings. - Prayer points. - Scripture references and
available verse text. - Clear source labels and attribution. - Clear
AI-generated labels. - Page numbers where appropriate.

Use a readable layout suitable for printing and mobile viewing.

### 11.2 Incomplete programmes

If a user requests export while some days are pending or failed: -
Explain that the programme is incomplete. - Offer an export of ready
days. - Do not silently omit pending days without indicating this in the
export. - If the user chooses a ready-days export, include a note that
it contains only currently generated days.

### 11.3 Export jobs

-   Generate exports asynchronously.
-   Store the export record and file key in PostgreSQL.
-   Store file bytes in R2.
-   Provide a short-lived presigned URL after authorization.
-   Reuse a valid cached export when its content version and format
    match.
-   Invalidate or regenerate when the programme content version changes.

------------------------------------------------------------------------

## 12. AI integration

### 12.1 Provider abstraction

Create an AI service interface so the application is not coupled to one
provider.

Conceptual interface: - `extract_prayer_points(...)` -
`generate_prayer_points(...)` - `validate_scripture_references(...)`
where supported by reliable data - `estimate_usage(...)` where provider
usage data is available

Implement provider adapters behind this interface. Provider credentials
must exist only on the backend.

### 12.2 AI extraction

The extraction prompt should: - Extract only content present in the
supplied page segments. - Preserve the original wording. - Return
structured data. - Include source page references from supplied
metadata. - Identify scripture references without inventing them. - Flag
uncertainty. - Avoid merging separate prayer points unless clearly part
of one point. - Avoid adding explanatory prose to source wording.

Validate the response with Pydantic. Reject malformed output and retry
carefully. Do not automatically publish extracted content.

### 12.3 AI prayer generation

For AI-assisted and hybrid programmes: - Use selected approved source
points as context. - Use the user's selected guides and categories as
constraints. - Keep each generated prayer point focused and distinct. -
Avoid repeating the same idea across a programme. - Do not falsely
attribute generated text to a source. - Do not fabricate direct
quotations or scripture text. - Store the model, provider, prompt
version and source context IDs. - Keep generated content separate from
the canonical source library unless an admin explicitly reviews and adds
it to the library.

### 12.4 Prompt and model versioning

Store: - Provider name. - Model identifier. - Prompt-template key and
version. - Request metadata. - Usage/cost metadata where available. -
Job ID. - Timestamp. - Validation outcome.

Do not store API keys or secrets in prompt logs. Apply appropriate
retention and privacy controls to prompt and output logs.

### 12.5 Cost controls

-   Use structured approved library records rather than resending source
    PDFs.
-   Limit context to relevant source points.
-   Generate in batches.
-   Set maximum output lengths.
-   Track token usage and estimated cost.
-   Provide configurable model/provider settings for administrators.
-   Avoid unnecessary LLM calls for random selection, balancing,
    navigation or progress calculations.

------------------------------------------------------------------------

## 13. Suggested database design

Use UUID primary keys unless there is a strong reason otherwise. Include
`created_at` and `updated_at` on mutable entities. Use UTC timestamps.

This is a logical schema; Codex should refine exact SQLAlchemy models
and constraints during implementation.

### 13.1 Core tables

#### `users`

-   `id`
-   `firebase_uid` --- unique
-   `email`
-   `display_name`
-   `role` --- user, admin, superadmin
-   `is_active`
-   `created_at`
-   `updated_at`

#### `prayer_categories`

-   `id`
-   `name`
-   `slug` --- unique
-   `description`
-   `sort_order`
-   `is_active`
-   `created_at`
-   `updated_at`

#### `prayer_guides`

-   `id`
-   `title`
-   `description`
-   `category_id` --- nullable if a guide spans categories
-   `publisher`
-   `publication_date`
-   `status`
-   `created_by`
-   `created_at`
-   `updated_at`

#### `source_documents`

-   `id`
-   `guide_id`
-   `title`
-   `original_filename`
-   `mime_type`
-   `file_size`
-   `r2_object_key`
-   `page_count`
-   `processing_status`
-   `extraction_method`
-   `uploaded_by`
-   `created_at`
-   `updated_at`

#### `source_document_pages`

Optional but recommended when page-level extraction needs to be
inspected. - `id` - `source_document_id` - `page_number` -
`extracted_text` - `ocr_used` - `extraction_quality_metadata`

#### `source_prayer_points`

-   `id`
-   `guide_id`
-   `source_document_id`
-   `source_page`
-   `category_id`
-   `original_source_text`
-   `approved_display_text`
-   `review_status` --- draft, approved, rejected, archived
-   `extraction_confidence`
-   `extraction_metadata` --- JSONB
-   `created_by`
-   `reviewed_by`
-   `reviewed_at`
-   `created_at`
-   `updated_at`
-   `version`

#### `scripture_references`

-   `id`
-   `book`
-   `chapter`
-   `start_verse`
-   `end_verse`
-   `translation`
-   `verse_text` --- nullable
-   `text_source`
-   `created_at`
-   `updated_at`

#### `prayer_point_scriptures`

-   `prayer_point_id`
-   `scripture_reference_id`
-   `sort_order`

### 13.2 Programme tables

#### `programmes`

-   `id`
-   `user_id`
-   `name`
-   `total_days`
-   `prayers_per_day`
-   `generation_mode` --- original, ai_assisted, hybrid
-   `distribution_strategy` --- random, balanced
-   `status`
-   `plan_seed`
-   `plan_version`
-   `batch_size`
-   `created_at`
-   `updated_at`
-   `archived_at`

#### `programme_guides`

-   `programme_id`
-   `guide_id`

#### `programme_days`

-   `id`
-   `programme_id`
-   `day_number`
-   `generation_status`
-   `completion_status`
-   `completed_at`
-   `batch_number`
-   `content_version`
-   `created_at`
-   `updated_at`

Unique constraint: `(programme_id, day_number)`.

#### `programme_prayers`

-   `id`
-   `programme_day_id`
-   `position`
-   `content_type` --- original or ai_generated
-   `source_prayer_point_id` --- nullable
-   `text_snapshot`
-   `source_guide_title_snapshot`
-   `source_document_title_snapshot`
-   `source_page_snapshot`
-   `scripture_snapshot` --- JSONB or normalized relation
-   `generation_metadata` --- JSONB
-   `created_at`
-   `updated_at`

Unique constraint: `(programme_day_id, position)`.

The snapshot fields are important. If an administrator later edits a
source prayer point or guide title, a previously created programme must
remain historically consistent.

#### `programme_progress_events`

-   `id`
-   `programme_id`
-   `programme_day_id`
-   `user_id`
-   `event_type`
-   `created_at`

A simpler implementation may use completion fields on `programme_days`
initially. Keep ownership and event history in mind.

### 13.3 Job and export tables

#### `generation_jobs`

-   `id`
-   `user_id`
-   `programme_id` --- nullable for document-processing jobs
-   `source_document_id` --- nullable
-   `job_type`
-   `status`
-   `batch_number`
-   `start_day`
-   `end_day`
-   `progress`
-   `attempt_count`
-   `error_code`
-   `error_message`
-   `celery_task_id`
-   `idempotency_key` --- unique where appropriate
-   `started_at`
-   `finished_at`
-   `created_at`
-   `updated_at`

#### `programme_exports`

-   `id`
-   `programme_id`
-   `user_id`
-   `format`
-   `scope` --- full or selected_days
-   `selected_days` --- JSONB or normalized relation
-   `content_version`
-   `status`
-   `r2_object_key`
-   `file_size`
-   `created_at`
-   `expires_at`

#### `admin_audit_logs`

-   `id`
-   `actor_user_id`
-   `action`
-   `entity_type`
-   `entity_id`
-   `before_data` --- JSONB, where appropriate
-   `after_data` --- JSONB, where appropriate
-   `created_at`

### 13.4 Database design requirements

-   Add indexes for foreign keys and common filters.
-   Add unique constraints to prevent duplicate programme days and
    prayer positions.
-   Use transactions for multi-record programme creation and batch
    persistence.
-   Use JSONB only for flexible metadata, not as a replacement for core
    relational fields.
-   Use soft archival where historical references must remain valid.
-   Ensure user ownership is checked in every programme query.
-   Use migrations for every schema change.
-   Consider PostgreSQL full-text search when the prayer library grows.
-   `pgvector` is optional and should not be added until semantic search
    is a real requirement.

------------------------------------------------------------------------

## 14. API design

Use versioned endpoints under `/api/v1`. Return consistent error
structures and use Pydantic request/response models.

### 14.1 Authentication and user

-   `GET /api/v1/me`
-   `PATCH /api/v1/me`

Authentication is provided by Firebase; the API verifies the Firebase
token.

### 14.2 Prayer library

-   `GET /api/v1/guides`
-   `GET /api/v1/guides/{guide_id}`
-   `GET /api/v1/categories`
-   `GET /api/v1/prayer-points`
-   `GET /api/v1/prayer-points/{prayer_point_id}`

User-facing endpoints must return only published guides and approved
prayer points.

### 14.3 Admin document management

-   `POST /api/v1/admin/guides`
-   `PATCH /api/v1/admin/guides/{guide_id}`
-   `GET /api/v1/admin/documents`
-   `POST /api/v1/admin/documents/upload-url`
-   `POST /api/v1/admin/documents/complete-upload`
-   `GET /api/v1/admin/documents/{document_id}`
-   `POST /api/v1/admin/documents/{document_id}/process`
-   `POST /api/v1/admin/documents/{document_id}/retry`
-   `GET /api/v1/admin/documents/{document_id}/extracted-points`
-   `PATCH /api/v1/admin/prayer-points/{prayer_point_id}`
-   `POST /api/v1/admin/prayer-points/{prayer_point_id}/approve`
-   `POST /api/v1/admin/prayer-points/{prayer_point_id}/reject`
-   `POST /api/v1/admin/prayer-points/bulk-review`

Use direct-to-R2 upload with a short-lived presigned upload URL where
appropriate. The backend must verify the completed object, size and
expected metadata before queuing processing.

### 14.4 Programmes

-   `POST /api/v1/programmes`
-   `GET /api/v1/programmes`
-   `GET /api/v1/programmes/{programme_id}`
-   `GET /api/v1/programmes/{programme_id}/days`
-   `GET /api/v1/programmes/{programme_id}/days/{day_number}`
-   `POST /api/v1/programmes/{programme_id}/days/{day_number}/complete`
-   `POST /api/v1/programmes/{programme_id}/days/{day_number}/reopen`
-   `POST /api/v1/programmes/{programme_id}/generate-next-batch`
-   `POST /api/v1/programmes/{programme_id}/retry-failed-batch`
-   `POST /api/v1/programmes/{programme_id}/regenerate`
-   `PATCH /api/v1/programmes/{programme_id}`
-   `POST /api/v1/programmes/{programme_id}/archive`
-   `DELETE /api/v1/programmes/{programme_id}`

Regeneration endpoints must require explicit intent and appropriate
confirmation/version information.

### 14.5 Jobs

-   `GET /api/v1/jobs/{job_id}`
-   `GET /api/v1/programmes/{programme_id}/jobs`

Job responses should include status, progress, relevant batch/day range
and a safe user-facing error message.

### 14.6 Exports

-   `POST /api/v1/programmes/{programme_id}/exports`
-   `GET /api/v1/exports/{export_id}`
-   `GET /api/v1/exports/{export_id}/download`

The download endpoint must verify ownership and return a short-lived
signed URL or stream the file.

### 14.7 API conventions

-   Use pagination for library and admin lists.
-   Use filtering and sorting where appropriate.
-   Validate all IDs and ownership.
-   Use HTTP status codes consistently.
-   Avoid returning stack traces or internal provider errors.
-   Add request IDs for tracing.
-   Use idempotency keys for programme creation and job-triggering
    endpoints where duplicate submissions are possible.
-   Document the API with FastAPI OpenAPI output.

------------------------------------------------------------------------

## 15. Admin dashboard screens

### 15.1 Admin overview

Show: - Total guides. - Total source documents. - Documents awaiting
review. - Approved prayer points. - Failed processing jobs. - Recent
administrative activity.

### 15.2 Prayer guide management

-   List guides.
-   Create and edit guides.
-   Assign categories.
-   Publish, archive or unpublish guides.
-   View documents belonging to each guide.

### 15.3 Document upload and processing

-   Upload PDF.
-   Show upload and processing progress.
-   Show document state.
-   Display page count and extraction diagnostics.
-   Retry failed processing.
-   View extracted prayer points grouped by page.

### 15.4 Review workspace

For each extracted prayer point, show: - Extracted text. - Source
page. - Source document and guide. - Category. - Scripture references. -
Confidence indicator where available. - Edit action. - Approve action. -
Reject action.

The admin should be able to compare the extracted content with the
original PDF page. Provide a secure PDF preview or page view when
practical.

### 15.5 Category and user management

-   Manage categories.
-   View users.
-   Assign or revoke admin roles only for authorized superadmins.
-   Record sensitive administrative actions in audit logs.

------------------------------------------------------------------------

## 16. Mobile application screens

### 16.1 Authentication

-   Sign in.
-   Sign up if enabled.
-   Password recovery handled through Firebase.
-   Profile and sign-out.

### 16.2 Home

-   Welcome area.
-   Create programme action.
-   Active programme card.
-   Recent programmes.
-   Progress summary.

### 16.3 Create programme

Fields: - Programme name. - Number of days. - Prayer points per day. -
Selected guides. - Random mix or balanced distribution. - Original,
AI-assisted or hybrid mode.

Show a concise summary before creation: - Total number of prayer
points. - Selected guides. - Generation mode. - Batch size. - Any source
availability warning.

### 16.4 Programme overview

-   All programme days visible.
-   Ready/pending/generating/failed status.
-   Completed/not-completed state.
-   Overall progress.
-   Continue reading.
-   Generate next batch.
-   Export.

### 16.5 Daily reader

-   Clean reading typography.
-   Clear prayer numbering.
-   Scripture references.
-   Source/AI labels.
-   Previous and next navigation.
-   Mark day complete.
-   Accessible font sizes and adequate spacing.

### 16.6 Programme history

-   Active programmes.
-   Completed programmes.
-   Archived programmes.
-   Reopen and export actions.

### 16.7 UI/UX expectations

-   Mobile-first layouts.
-   Accessible contrast.
-   Loading, empty, error and offline states.
-   Avoid overly dense screens.
-   Confirm destructive actions.
-   Do not show buttons that have no implemented behavior.
-   Use optimistic UI only where rollback is safe.
-   Keep server data synchronized with TanStack Query
    invalidation/refetch patterns.

------------------------------------------------------------------------

## 17. Security, privacy and content governance

-   Verify Firebase ID tokens on the backend.
-   Enforce role-based access control.
-   Enforce programme ownership on every read and write.
-   Store source documents and exports in private R2 buckets.
-   Use short-lived presigned URLs.
-   Validate file type, size and file signatures; do not rely only on
    filename extensions.
-   Apply rate limits to authentication-sensitive and expensive
    generation endpoints.
-   Keep LLM API keys and R2 credentials on the backend.
-   Never expose secrets in mobile or browser bundles.
-   Sanitize filenames and metadata.
-   Protect against path traversal and unsafe file handling.
-   Use least-privilege service credentials.
-   Log security-relevant events without logging secrets or unnecessary
    personal data.
-   Keep backups and test database restoration.
-   Provide appropriate account deletion and data-retention behavior.
-   Make sure administrators upload content they are authorized to store
    and distribute.
-   Retain source attribution and content provenance.
-   Do not allow AI output to be presented as an exact source quotation.

------------------------------------------------------------------------

## 18. Reliability and observability

### 18.1 Job monitoring

Track: - Job type. - Job status. - Queue wait time. - Processing
duration. - Retry count. - Failure reason. - Related
document/programme. - Provider/model where relevant.

Use Flower for worker visibility in development and controlled
operations environments. Do not expose Flower publicly without
authentication and network restrictions.

### 18.2 Logging

Use structured logs with: - Timestamp. - Log level. - Request ID. - User
ID where appropriate. - Job ID. - Entity ID. - Operation. - Error code.

Do not log access tokens, API keys, passwords, full private documents or
sensitive user content unnecessarily.

### 18.3 Failure handling

-   Provide useful user-facing messages.
-   Keep technical details in protected logs.
-   Retry transient network/provider errors.
-   Do not retry permanent invalid-input errors indefinitely.
-   Ensure a worker crash does not lose the authoritative job state.
-   Provide admin visibility into failed document processing.
-   Provide users with retry actions for failed generation batches.

------------------------------------------------------------------------

## 19. Testing strategy

### 19.1 Backend tests

Use Pytest.

Test: - Firebase token verification behavior. - User ownership and role
authorization. - Guide and category CRUD. - PDF upload validation. -
Text extraction and OCR decision logic. - Extraction schema
validation. - Admin approval/rejection. - Random selection and balanced
distribution. - Duplicate prevention. - Programme planning. - Batch
generation and idempotency. - Retry behavior. - Completion tracking. -
Export generation. - Presigned download authorization.

Use mocked AI providers for deterministic tests. Do not require paid LLM
calls in normal CI.

### 19.2 Mobile tests

Test: - Authentication states. - Programme creation validation. - Guide
selection. - Programme overview states. - Daily reader navigation. -
Completion and reopening. - Export request and download states. - Error
and offline states.

### 19.3 Admin tests

Test: - Role-protected routes. - Guide/document management. - Upload
flow. - Processing status. - Review and approval. - Failed-job retry. -
Category management.

### 19.4 Integration and end-to-end tests

At minimum, validate this end-to-end workflow: 1. Admin creates a guide.
2. Admin uploads a PDF. 3. Worker extracts text. 4. OCR fallback is
exercised on a scanned test PDF. 5. AI extraction returns structured
draft prayer points. 6. Admin approves points. 7. User creates a 10-day
original programme. 8. System plans all days and creates the first
batch. 9. User reads a ready day and marks it complete. 10. The next
batch is generated. 11. User exports the entire programme to PDF and
DOCX. 12. User can reopen the programme and see unchanged content.

------------------------------------------------------------------------

## 20. Repository structure

Use a monorepo so the mobile app, admin dashboard, backend and shared
documentation remain in one repository.

Suggested structure:

``` text
prayerpath/
├── apps/
│   ├── mobile/
│   │   ├── app/
│   │   ├── src/
│   │   │   ├── components/
│   │   │   ├── features/
│   │   │   ├── hooks/
│   │   │   ├── lib/
│   │   │   ├── services/
│   │   │   ├── store/
│   │   │   └── types/
│   │   ├── assets/
│   │   └── package.json
│   └── admin/
│       ├── app/
│       ├── components/
│       ├── features/
│       ├── lib/
│       ├── services/
│       └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── workers/
│   │   ├── integrations/
│   │   │   ├── ai/
│   │   │   ├── firebase/
│   │   │   └── storage/
│   │   └── main.py
│   ├── migrations/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
├── infrastructure/
│   ├── docker/
│   └── scripts/
├── docs/
│   ├── architecture/
│   └── decisions/
├── .env.example
├── docker-compose.yml
├── PROJECT.md
└── README.md
```

Codex may adjust the exact folder structure if it has a clear technical
reason, but it must preserve separation of concerns and avoid putting
all backend logic in route handlers.

------------------------------------------------------------------------

## 21. Environment configuration

Create `.env.example` with placeholders only. Never commit actual
secrets.

Expected backend variables include:

``` env
APP_ENV=development
APP_NAME=PrayerPath
API_V1_PREFIX=/api/v1
SECRET_KEY=replace_me
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/prayerpath
REDIS_URL=redis://localhost:6379/0

FIREBASE_PROJECT_ID=
FIREBASE_SERVICE_ACCOUNT_JSON=

R2_ACCOUNT_ID=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_BUCKET_NAME=
R2_ENDPOINT_URL=

AI_PROVIDER=
AI_API_KEY=
AI_MODEL=

MAX_UPLOAD_SIZE_MB=50
PROGRAMME_DEFAULT_BATCH_SIZE=5
PROGRAMME_MAX_DAYS=30
PROGRAMME_MAX_PRAYERS_PER_DAY=10
```

Use the correct PostgreSQL driver and SQLAlchemy URL for the chosen
implementation. For production, inject secrets through the hosting
platform's secret manager or environment configuration.

Mobile and admin apps should have separate public configuration files
containing only non-secret API base URLs and Firebase client
configuration. Never place privileged Firebase service-account
credentials in a client app.

------------------------------------------------------------------------

## 22. Local development

Use Docker Compose for: - PostgreSQL. - Redis. - FastAPI. - Celery
worker. - Flower.

The mobile and admin applications may run using their normal development
servers.

A new developer should be able to: 1. Clone the repository. 2. Copy
`.env.example` to `.env`. 3. Add required local Firebase and AI
credentials, or use documented mock/test modes. 4. Start infrastructure
with Docker Compose. 5. Run Alembic migrations. 6. Start the API. 7.
Start a Celery worker. 8. Start the admin dashboard. 9. Start the Expo
mobile application.

Provide seed data for categories and a small development-only sample
library. Do not use copyrighted source documents as seed data unless
their use is authorized.

------------------------------------------------------------------------

## 23. Implementation phases

Codex should implement the project in vertical, testable phases. Do not
generate the entire application in one unreviewed code dump.

### Phase 0 --- Project foundation

-   Create monorepo.
-   Configure TypeScript and Python tooling.
-   Configure Docker Compose.
-   Add PostgreSQL and Redis.
-   Set up FastAPI.
-   Set up Next.js admin.
-   Set up Expo mobile.
-   Add linting, formatting and test commands.
-   Add environment templates and README.

**Acceptance criteria** - All apps start locally. - API health endpoint
works. - Database connection works. - Redis connection works. - Basic CI
checks pass.

### Phase 1 --- Authentication and database

-   Firebase authentication integration.
-   Backend token verification.
-   User provisioning.
-   Roles and permissions.
-   SQLAlchemy models.
-   Alembic migrations.
-   Seed categories.

**Acceptance criteria** - Authenticated users can access `/me`. -
Unauthenticated requests are rejected. - Admin endpoints reject normal
users. - Users cannot access another user's records.

### Phase 2 --- Admin prayer library

-   Guide CRUD.
-   Category management.
-   PDF upload to R2.
-   Source document records.
-   Document processing status.
-   Admin document list and detail pages.

**Acceptance criteria** - Admin can upload a PDF. - Original file is
stored privately. - Unauthorized users cannot retrieve it. - Document
metadata and status are persisted.

### Phase 3 --- Extraction and review

-   PyMuPDF extraction.
-   OCRmyPDF/Tesseract fallback.
-   Page-aware extracted text.
-   AI extraction provider abstraction.
-   Structured extraction validation.
-   Draft prayer-point storage.
-   Review, edit, approve and reject UI.
-   Audit logs.

**Acceptance criteria** - Text-based PDFs extract correctly. - Scanned
PDFs use OCR fallback. - Extracted points retain page provenance. - No
point becomes user-visible before approval. - Admin can review and
approve points.

### Phase 4 --- Original programme compilation

-   Programme creation API and UI.
-   Guide selection.
-   Random and balanced distribution.
-   Complete programme plan.
-   Duplicate prevention.
-   Day and prayer snapshots.
-   Programme overview.
-   Daily reader.
-   Completion tracking.

**Acceptance criteria** - User can create programmes with supported
durations and prayer counts. - All programme days are planned. - Opening
a day does not change content. - No duplicate source points appear
within a programme unless explicitly permitted. - Source wording and
attribution are retained.

### Phase 5 --- Background batches and reliability

-   Celery jobs.
-   Redis broker.
-   Batch scheduling.
-   Job status API.
-   Progress display.
-   Retry and idempotency.
-   Automatic next-batch prompt/trigger.

**Acceptance criteria** - First batch is generated without keeping the
app open. - Later batches can be queued independently. - Worker restart
does not corrupt programme state. - Retry does not duplicate successful
content. - Users see pending, generating, ready and failed states.

### Phase 6 --- AI-assisted and hybrid modes

-   AI generation prompts and provider adapters.
-   Source-context selection.
-   Hybrid allocation.
-   AI labels.
-   Generation metadata and usage tracking.
-   Regeneration/version behavior.

**Acceptance criteria** - AI-generated content is never mislabelled as
source text. - Hybrid programmes distinguish each content type. -
Generated content is persisted and stable. - Provider failures can be
retried safely.

### Phase 7 --- Export and history

-   PDF export.
-   DOCX export.
-   Full and selected-day export.
-   R2 export storage.
-   Presigned downloads.
-   Export caching/versioning.
-   Programme history and archive.

**Acceptance criteria** - User can export a complete ready programme. -
User can export selected days. - Incomplete export is clearly
identified. - Only the owner can download their export. - Export labels
preserve source and AI distinctions.

### Phase 8 --- Hardening and release

-   End-to-end tests.
-   Security review.
-   Performance checks.
-   Error monitoring.
-   Database backup and restore procedure.
-   Deployment configuration.
-   User-facing empty/error states.
-   Admin operational documentation.

**Acceptance criteria** - Critical workflows pass automated tests. -
Production secrets are not committed. - Admin and user permissions are
verified. - Backups and restore are documented. - Deployment and
rollback instructions exist.

------------------------------------------------------------------------

## 24. Non-functional requirements

### Performance

-   Paginate library and admin lists.
-   Avoid loading all programme prayers when only one day is required.
-   Use indexes for common queries.
-   Keep PDF/OCR/AI/export workloads out of synchronous API requests.
-   Set sensible request and worker timeouts.
-   Use batch sizes to control LLM cost and processing time.

### Scalability

-   API and Celery workers should be independently scalable.
-   Keep workers stateless apart from durable database and object
    storage state.
-   Use R2 for files rather than storing file bytes in PostgreSQL.
-   Use PostgreSQL as the canonical source of application state.

### Accessibility

-   Support readable font scaling.
-   Use semantic labels and accessible controls.
-   Ensure adequate color contrast.
-   Do not communicate state using color alone.

### Maintainability

-   Keep route handlers thin.
-   Put business logic in services.
-   Keep persistence logic in repositories or clearly separated
    data-access modules.
-   Use typed schemas.
-   Add tests for business rules.
-   Document architectural decisions.
-   Avoid premature microservices; start with a modular monolith plus
    background workers.

------------------------------------------------------------------------

## 25. Important business rules

1.  Only approved prayer points from published guides are available to
    ordinary users.
2.  Original source wording must not be silently rewritten.
3.  Every original prayer point in a programme must retain source
    attribution.
4.  AI-generated content must be labelled.
5.  A programme is planned once and remains stable unless the user
    explicitly regenerates it.
6.  Programme days are persisted individually.
7.  A day is not complete merely because it was opened.
8.  Batch jobs must be idempotent.
9.  Failed jobs must not erase successful days.
10. Users can only access their own programmes and exports.
11. Source-document edits must not mutate existing programme snapshots.
12. Exported content must preserve original/AI distinctions.
13. Do not generate all 30 days in a single LLM request.
14. Do not call an LLM for ordinary random selection or balancing.
15. Do not require prayer duration in programme creation.
16. Do not convert every source PDF into Markdown as a mandatory
    processing step.

------------------------------------------------------------------------

## 26. Codex execution instructions

Treat this document as the product and engineering source of truth.

Before implementing: 1. Inspect the existing repository and report its
current state. 2. Identify existing code that can be reused safely. 3.
Propose a concise implementation plan for the current phase. 4. Identify
any conflict between existing code and this specification. 5. Do not
delete or rewrite working code without explaining why.

During implementation: - Work phase by phase. - Implement complete
vertical slices. - Create migrations for schema changes. - Add tests
alongside business logic. - Run linting, type checks and tests after
each meaningful phase. - Keep `.env.example` updated. - Never commit
secrets. - Do not use mock data as if it were production data. - Do not
leave fake buttons or placeholder actions presented as completed
features. - If a provider credential is missing, implement a clear
development mock or adapter interface rather than hardcoding
credentials. - Do not silently change product behavior described in this
document. - Ask for clarification only when a decision materially
affects data integrity, security, cost or user-facing behavior.

At the end of each phase, report: - What was implemented. - Files and
major modules changed. - Database migrations added. - Tests run and
their results. - Required environment variables. - How to run and verify
the phase. - Known limitations and the next recommended phase.

Do not claim a phase is complete unless its acceptance criteria have
been tested.

------------------------------------------------------------------------

## 27. Initial build instruction

Start with **Phase 0 --- Project foundation**.

First inspect the repository. If it is empty, create the monorepo
structure described above. Then configure the development environment
and verify that the API, PostgreSQL, Redis, Celery worker, admin
dashboard and Expo mobile application can be started independently.

Do not begin implementing all product features at once. Complete Phase
0, provide a concise report and wait for review before proceeding to
Phase 1.
