# Private PDF storage setup

## Configure the backend

1. Create a Cloudflare R2 bucket. Keep public access disabled: do not enable an
   `r2.dev` URL or attach a public custom domain.
2. Create an R2 API token with Object Read & Write permission scoped to this bucket.
3. Fill these entries in the project-root `.env` (template: `.env.example`):
   - `R2_ACCOUNT_ID`: Cloudflare account ID.
   - `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY`: the token's S3 credentials.
   - `R2_BUCKET_NAME`: exact bucket name.
   - `R2_ENDPOINT_URL`: optional exact HTTPS S3 endpoint shown in the dashboard;
     set it for a jurisdiction-specific bucket. Otherwise the account endpoint
     is derived automatically.
   - `MAX_UPLOAD_SIZE_MB`: defaults to 50; supported range is 1–100.
4. Restart the API. Keep these credentials in the backend environment only.

The adapter uses Cloudflare's [Boto3 configuration](https://developers.cloudflare.com/r2/examples/aws/boto3/)
and [presigned URL flow](https://developers.cloudflare.com/r2/api/s3/presigned-urls/).
Upload URLs expire after 10 minutes and sign the PDF content type and exact size.
Download links expire after 60 seconds. Treat both as temporary access credentials.

## Browser upload access

Set this CORS policy on the bucket for local development. Replace the origin with
your exact HTTPS admin dashboard origin when deployed; add other origins only if
that dashboard actually runs there.

```json
[
  {
    "AllowedOrigins": ["http://localhost:3000"],
    "AllowedMethods": ["PUT"],
    "AllowedHeaders": ["Content-Type"],
    "MaxAgeSeconds": 3600
  }
]
```

Downloads navigate to attachment URLs and do not use browser cross-origin fetch.
See [Cloudflare's CORS instructions](https://developers.cloudflare.com/r2/buckets/cors/).

## Expire temporary uploads

Add a bucket lifecycle rule that deletes objects under **`staging/`** after one
day. Do not apply this rule to `originals/`. Pending database records remain so an
administrator can upload the file again with a fresh URL after temporary bytes
expire. The application does not provision this lifecycle rule automatically.

Completion checks actual byte size, MIME metadata and the `%PDF-` header, then
copies the matching object version to `originals/` using a conditional copy. R2
supports the required [conditional S3 operations](https://developers.cloudflare.com/r2/api/s3/api/).
A reused upload link can only overwrite staging, not a completed original. A row
lock serializes completion and the database records an audit event once. If the
copy succeeds but the database commit fails, retry completion; staging is retained
for this purpose. Orphaned originals from permanently abandoned database failures
require operator reconciliation; no automatic cleanup of originals is performed.

These are upload checks, not full PDF parsing or malware scanning. Page counts,
text extraction and review belong to the next phase. Originals are downloaded as
attachments, not embedded in the admin page.

## Start and check

Install Python dependencies and apply migrations from the repository root:

```powershell
uv sync --locked --project backend
Push-Location backend
uv run alembic upgrade head
Pop-Location
```

For Docker, rebuild the API/worker images and run
`docker compose run --rm api alembic upgrade head` instead of the host migration.
Client dependencies still require `npm install` from the project root.

After Firebase sign-in and first-admin setup:

1. Create a draft guide in **Manage prayer library**.
2. Expand the guide and upload a PDF. Watch transfer progress and verification.
3. Open **View source documents**, inspect its detail page, and download the original.
4. Interrupt an upload. Resume it from the document detail page with the same
   filename and size, or retry verification if the transfer already finished.
5. Confirm an ordinary member cannot list, upload or download documents.
6. Confirm anonymous access to bucket objects is denied and the staging lifecycle
   rule is configured.

Live R2, browser CORS, Firebase and PostgreSQL checks must pass before release.
Unit tests use an injected storage adapter and cannot verify your bucket settings.
