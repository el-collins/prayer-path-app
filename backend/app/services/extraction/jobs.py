import hashlib
import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import AdminAuditLog, DocumentPage, ExtractionJob, SourceDocument, SourcePrayerPoint
from app.services.extraction.identifier import (
    PROMPT_VERSION,
    PrayerIdentifier,
    get_identifier,
    validate_identification,
)
from app.services.extraction.pdf import ExtractedPage, ExtractionError, extract_isolated
from app.services.storage import DocumentStorage, get_document_storage
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def lease_active(job: ExtractionJob) -> bool:
    return bool(job.lease_until and utc(job.lease_until) > datetime.now(UTC))


def owned_job(db: Session, job_id: uuid.UUID, token: uuid.UUID) -> ExtractionJob | None:
    job = db.scalar(select(ExtractionJob).where(ExtractionJob.id == job_id).with_for_update())
    return job if job and job.run_token == token and job.status == "running" else None


def queue_identification(
    engine: Engine, document_id: uuid.UUID, requested_by: uuid.UUID, settings: Settings
) -> None:
    """Auto-chain identification right after extraction finishes, so an admin
    doesn't have to click twice for the one thing they always do next. Never
    lets an auto-chain failure affect the extract job's own "completed" status
    — on any problem here, the admin still has the manual retry button."""
    try:
        get_identifier(settings)
    except ExtractionError:
        return  # No AI provider configured; text/OCR and manual review still work.
    try:
        with Session(engine) as db:
            job = db.scalar(
                select(ExtractionJob)
                .where(ExtractionJob.document_id == document_id, ExtractionJob.kind == "identify")
                .with_for_update()
            )
            if job and (
                job.status == "completed"
                or (job.status in {"queued", "running"} and lease_active(job))
            ):
                return
            if job is None:
                job = ExtractionJob(
                    document_id=document_id, kind="identify", requested_by=requested_by
                )
                db.add(job)
            token = uuid.uuid4()
            job.status, job.stage, job.error_message = "queued", "queued", None
            job.run_token = token
            job.requested_by = requested_by
            job.lease_until = datetime.now(UTC) + timedelta(minutes=15)
            db.commit()
            job_id = job.id
        celery_app.send_task(
            "prayerpath.process_document", args=[str(job_id), str(token)], retry=False
        )
    except Exception:
        logger.error("auto_chain_identify_failed document_id=%s", document_id)


def run_job(
    engine: Engine,
    settings: Settings,
    job_id: uuid.UUID,
    token: uuid.UUID,
    storage: DocumentStorage | None = None,
    identifier: PrayerIdentifier | None = None,
    extractor: Callable[[Path, int, str], list[ExtractedPage]] = extract_isolated,
) -> None:
    with Session(engine, expire_on_commit=False) as db:
        job = db.scalar(select(ExtractionJob).where(ExtractionJob.id == job_id).with_for_update())
        if not job or job.status != "queued" or job.run_token != token:
            return
        job.status = "running"
        job.stage = "extracting_text_and_ocr" if job.kind == "extract" else "identifying_prayers"
        job.attempt_count += 1
        job.lease_until = datetime.now(UTC) + timedelta(minutes=15)
        document = db.get(SourceDocument, job.document_id)
        if document is None:
            return
        key, kind, document_id = document.r2_object_key, job.kind, document.id
        db.commit()
    try:
        if kind == "extract":
            storage = storage or get_document_storage(settings)
            with TemporaryDirectory(prefix="prayerpath-extract-") as directory:
                path = Path(directory) / "original.pdf"
                storage.download_file(key, path, settings.max_upload_size_mb * 1024 * 1024)
                pages = extractor(path, settings.extraction_max_pages, settings.ocr_language)
            with Session(engine) as db:
                job = owned_job(db, job_id, token)
                if job is None:
                    return
                existing_numbers = set(
                    db.scalars(
                        select(DocumentPage.page_number).where(
                            DocumentPage.document_id == document_id
                        )
                    )
                )
                for extracted_page in pages:
                    if extracted_page.page_number not in existing_numbers:
                        db.add(
                            DocumentPage(
                                document_id=document_id,
                                page_number=extracted_page.page_number,
                                text=extracted_page.text,
                                ocr_used=extracted_page.ocr_used,
                                needs_review=extracted_page.needs_review,
                            )
                        )
                job.total_pages = job.completed_pages = len(pages)
                db.commit()
        else:
            provider = identifier or get_identifier(settings)
            with Session(engine) as db:
                page_ids = list(
                    db.scalars(
                        select(DocumentPage.id)
                        .where(DocumentPage.document_id == document_id)
                        .order_by(DocumentPage.page_number)
                    )
                )
            if not page_ids:
                raise ExtractionError("Extract the PDF text before identifying prayers.")
            for page_id in page_ids:
                with Session(engine) as db:
                    job = owned_job(db, job_id, token)
                    if job is None:
                        return
                    page = db.get(DocumentPage, page_id)
                    if page is None or page.identified:
                        continue
                    text, number = page.text, page.page_number
                    job.total_pages = len(page_ids)
                    job.lease_until = datetime.now(UTC) + timedelta(minutes=3)
                    db.commit()
                result = provider.identify(text, number) if text.strip() else None
                if result is not None:
                    validate_identification(result, text)
                with Session(engine) as db:
                    job = owned_job(db, job_id, token)
                    if job is None:
                        return
                    page = db.scalar(
                        select(DocumentPage).where(DocumentPage.id == page_id).with_for_update()
                    )
                    if page is None or page.identified:
                        continue
                    existing = set(
                        db.scalars(
                            select(SourcePrayerPoint.source_hash).where(
                                SourcePrayerPoint.page_id == page_id
                            )
                        )
                    )
                    for item in result.items if result else []:
                        digest = source_hash(item.source_text)
                        if digest not in existing:
                            db.add(
                                SourcePrayerPoint(
                                    page_id=page_id,
                                    original_source_text=item.source_text,
                                    source_hash=digest,
                                    scripture_references=item.scripture_references,
                                    review_note=item.review_note,
                                    # Auto-approved: members see extracted text as
                                    # soon as extraction finishes, no per-point
                                    # admin review required. Admins can still
                                    # reject or rewrite an individual point
                                    # afterwards (PUT /admin/points/{id}) if
                                    # extraction got something wrong.
                                    review_status="approved",
                                    extraction_metadata={
                                        "provider": provider.provider,
                                        "model": provider.model,
                                        "prompt_version": PROMPT_VERSION,
                                        "confidence": str(item.confidence),
                                        "job_id": str(job_id),
                                        "extracted_at": datetime.now(UTC).isoformat(),
                                    },
                                )
                            )
                    page.identified = True
                    job.completed_pages += 1
                    db.commit()
        with Session(engine) as db:
            job = owned_job(db, job_id, token)
            if job is None:
                return
            job.status, job.stage, job.error_message, job.lease_until = (
                "completed",
                "awaiting_review",
                None,
                None,
            )
            requested_by = job.requested_by
            db.add(
                AdminAuditLog(
                    actor_id=job.requested_by,
                    action=f"document.{kind}.completed",
                    target_id=document_id,
                    before_data={},
                    after_data={"job_id": str(job_id)},
                )
            )
            db.commit()
        if kind == "extract":
            queue_identification(engine, document_id, requested_by, settings)
    except Exception as error:
        # Log identifiers and error classes only, never source text/provider bodies.
        logger.error(
            "document_processing_failed job_id=%s error_type=%s", job_id, type(error).__name__
        )
        with Session(engine) as db:
            job = owned_job(db, job_id, token)
            if job is not None:
                job.status = "failed"
                job.stage = "failed"
                job.lease_until = None
                job.error_message = (
                    str(error)[:500]
                    if isinstance(error, ExtractionError)
                    else "Processing failed. Check storage and worker configuration, then retry."
                )
                db.commit()
