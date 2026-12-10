import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select

from app.api.dependencies import AdminUser, CurrentUser
from app.core.config import Settings, get_settings
from app.db import Database
from app.models import (
    AdminAuditLog,
    DocumentPage,
    ExtractionJob,
    PrayerCategory,
    PrayerGuide,
    SourceDocument,
    SourcePrayerPoint,
)
from app.schemas.review import (
    JobRead,
    PageRead,
    PointCreate,
    PointRead,
    PointReview,
    PublishRequest,
)
from app.services.extraction.identifier import get_identifier
from app.services.extraction.jobs import lease_active, source_hash
from app.services.extraction.pdf import ExtractionError
from app.workers.celery_app import celery_app

router = APIRouter(tags=["review"])


def dispatch(job_id: str, token: str) -> None:
    celery_app.send_task("prayerpath.process_document", args=[job_id, token], retry=False)


def get_dispatcher() -> Callable[[str, str], None]:
    return dispatch


@router.post("/admin/documents/{document_id}/process/{kind}", response_model=JobRead)
def queue_processing(
    document_id: uuid.UUID,
    kind: Literal["extract", "identify"],
    user: AdminUser,
    db: Database,
    settings: Annotated[Settings, Depends(get_settings)],
    dispatcher: Annotated[Callable[[str, str], None], Depends(get_dispatcher)],
) -> ExtractionJob:
    document = db.scalar(
        select(SourceDocument).where(SourceDocument.id == document_id).with_for_update()
    )
    if document is None:
        raise HTTPException(404, "Document not found.")
    if document.processing_status != "uploaded":
        raise HTTPException(409, "Finish uploading the document first.")
    if kind == "identify":
        try:
            get_identifier(settings)
        except ExtractionError as error:
            raise HTTPException(409, str(error)) from None
        if not db.scalar(
            select(DocumentPage.id).where(DocumentPage.document_id == document_id).limit(1)
        ):
            raise HTTPException(409, "Extract the PDF text first.")
    job = db.scalar(
        select(ExtractionJob).where(
            ExtractionJob.document_id == document_id, ExtractionJob.kind == kind
        )
    )
    if job and (
        job.status == "completed" or (job.status in {"queued", "running"} and lease_active(job))
    ):
        return job
    if job is None:
        job = ExtractionJob(document_id=document_id, kind=kind, requested_by=user.id)
        db.add(job)
    token = uuid.uuid4()
    job.status, job.stage, job.error_message = "queued", "queued", None
    job.run_token = token
    job.requested_by = user.id
    job.lease_until = datetime.now(UTC) + timedelta(minutes=15)
    db.flush()
    db.add(
        AdminAuditLog(
            actor_id=user.id,
            action=f"document.{kind}.queued",
            target_id=document_id,
            before_data={},
            after_data={"job_id": str(job.id)},
        )
    )
    db.commit()
    try:
        dispatcher(str(job.id), str(token))
    except Exception:
        db.refresh(job, with_for_update=True)
        if job.status == "queued" and job.run_token == token:
            job.status, job.stage, job.lease_until = "failed", "failed", None
            job.error_message = (
                "The processing queue is unavailable. Start Redis and the worker, then retry."
            )
            db.commit()
        raise HTTPException(503, "The processing queue is unavailable. Please retry.") from None
    db.refresh(job)
    return job


@router.get("/admin/documents/{document_id}/jobs", response_model=list[JobRead])
def jobs(document_id: uuid.UUID, user: AdminUser, db: Database) -> list[ExtractionJob]:
    return list(
        db.scalars(
            select(ExtractionJob)
            .where(ExtractionJob.document_id == document_id)
            .order_by(ExtractionJob.created_at)
        )
    )


@router.get("/admin/documents/{document_id}/pages", response_model=list[PageRead])
def pages(
    document_id: uuid.UUID,
    user: AdminUser,
    db: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=20)] = 1,
) -> list[DocumentPage]:
    return list(
        db.scalars(
            select(DocumentPage)
            .where(DocumentPage.document_id == document_id)
            .order_by(DocumentPage.page_number)
            .offset(offset)
            .limit(limit)
        )
    )


@router.get("/admin/pages/{page_id}/points", response_model=list[PointRead])
def points(page_id: uuid.UUID, user: AdminUser, db: Database) -> list[SourcePrayerPoint]:
    return list(
        db.scalars(
            select(SourcePrayerPoint)
            .where(SourcePrayerPoint.page_id == page_id)
            .order_by(SourcePrayerPoint.created_at, SourcePrayerPoint.id)
        )
    )


@router.post("/admin/pages/{page_id}/points", response_model=PointRead, status_code=201)
def create_point(
    page_id: uuid.UUID, payload: PointCreate, user: AdminUser, db: Database
) -> SourcePrayerPoint:
    page = db.scalar(select(DocumentPage).where(DocumentPage.id == page_id).with_for_update())
    if page is None:
        raise HTTPException(404, "Page not found.")
    if not payload.original_source_text.strip() or payload.original_source_text not in page.text:
        raise HTTPException(
            422, "Copy an exact passage from the extracted page, including line breaks."
        )
    digest = source_hash(payload.original_source_text)
    if db.scalar(
        select(SourcePrayerPoint.id).where(
            SourcePrayerPoint.page_id == page_id, SourcePrayerPoint.source_hash == digest
        )
    ):
        raise HTTPException(409, "This source passage already has a prayer point.")
    item = SourcePrayerPoint(
        page_id=page_id,
        original_source_text=payload.original_source_text,
        source_hash=digest,
        scripture_references=[],
        extraction_metadata={"provider": "manual", "created_by": str(user.id)},
    )
    db.add(item)
    db.flush()
    db.add(
        AdminAuditLog(
            actor_id=user.id,
            action="prayer.created",
            target_id=item.id,
            before_data={},
            after_data={"status": "draft"},
        )
    )
    db.commit()
    db.refresh(item)
    return item


@router.put("/admin/points/{point_id}", response_model=PointRead)
def review_point(
    point_id: uuid.UUID, payload: PointReview, user: AdminUser, db: Database
) -> SourcePrayerPoint:
    item = db.scalar(
        select(SourcePrayerPoint).where(SourcePrayerPoint.id == point_id).with_for_update()
    )
    if item is None:
        raise HTTPException(404, "Prayer point not found.")
    if item.version != payload.version:
        raise HTTPException(
            409, "Another administrator changed this prayer. Reload before reviewing."
        )
    if not payload.approved_display_text.strip():
        raise HTTPException(422, "Display text cannot be blank.")
    if payload.category_id and db.get(PrayerCategory, payload.category_id) is None:
        raise HTTPException(422, "Select an existing category.")
    if any(not ref.strip() or len(ref) > 100 for ref in payload.scripture_references):
        raise HTTPException(422, "Use non-empty scripture references of at most 100 characters.")
    before = {
        "status": item.review_status,
        "display_text": item.approved_display_text or "",
        "scriptures": str(item.scripture_references),
        "version": str(item.version),
    }
    for key, value in payload.model_dump(exclude={"version"}).items():
        setattr(item, key, value)
    item.version += 1
    item.reviewed_by, item.reviewed_at = user.id, datetime.now(UTC)
    db.add(
        AdminAuditLog(
            actor_id=user.id,
            action="prayer.reviewed",
            target_id=item.id,
            before_data=before,
            after_data={
                "status": item.review_status,
                "display_text": item.approved_display_text or "",
                "scriptures": str(item.scripture_references),
                "version": str(item.version),
            },
        )
    )
    db.commit()
    db.refresh(item)
    return item


def approved_count(db: Database, guide_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(SourcePrayerPoint)
            .join(DocumentPage)
            .join(SourceDocument)
            .where(
                SourceDocument.guide_id == guide_id, SourcePrayerPoint.review_status == "approved"
            )
        )
        or 0
    )


@router.post("/admin/guides/{guide_id}/publication")
def publication(
    guide_id: uuid.UUID, payload: PublishRequest, user: AdminUser, db: Database
) -> dict[str, str]:
    guide = db.scalar(select(PrayerGuide).where(PrayerGuide.id == guide_id).with_for_update())
    if guide is None:
        raise HTTPException(404, "Guide not found.")
    if payload.published and (guide.status == "archived" or approved_count(db, guide_id) == 0):
        raise HTTPException(
            409, "Restore the guide to draft and approve at least one prayer before publishing."
        )
    previous = guide.status
    guide.status = "published" if payload.published else "draft"
    db.add(
        AdminAuditLog(
            actor_id=user.id,
            action="guide.publication",
            target_id=guide.id,
            before_data={"status": previous},
            after_data={"status": guide.status},
        )
    )
    db.commit()
    return {"status": guide.status}


@router.get("/guides")
def member_guides(
    user: CurrentUser,
    db: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[dict[str, str | int | None]]:
    counts = (
        select(SourceDocument.guide_id, func.count(SourcePrayerPoint.id).label("approved_count"))
        .join(DocumentPage, DocumentPage.document_id == SourceDocument.id)
        .join(SourcePrayerPoint, SourcePrayerPoint.page_id == DocumentPage.id)
        .where(SourcePrayerPoint.review_status == "approved")
        .group_by(SourceDocument.guide_id)
        .subquery()
    )
    rows = db.execute(
        select(PrayerGuide, counts.c.approved_count)
        .join(counts, counts.c.guide_id == PrayerGuide.id)
        .where(PrayerGuide.status == "published")
        .order_by(PrayerGuide.title, PrayerGuide.id)
        .offset(offset)
        .limit(limit)
    )
    result: list[dict[str, str | int | None]] = []
    for row in rows:
        guide = cast(PrayerGuide, row[0])
        result.append(
            {
                "id": str(guide.id),
                "title": guide.title,
                "description": guide.description,
                "category_id": str(guide.category_id) if guide.category_id else None,
                "approved_point_count": int(row[1]),
            }
        )
    return result


@router.get("/guides/{guide_id}/points")
def member_points(
    guide_id: uuid.UUID,
    user: CurrentUser,
    db: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[dict[str, object]]:
    guide = db.get(PrayerGuide, guide_id)
    if guide is None or guide.status != "published":
        raise HTTPException(404, "Published guide not found.")
    rows = db.execute(
        select(SourcePrayerPoint, DocumentPage, SourceDocument)
        .join(DocumentPage, DocumentPage.id == SourcePrayerPoint.page_id)
        .join(SourceDocument, SourceDocument.id == DocumentPage.document_id)
        .where(SourceDocument.guide_id == guide_id, SourcePrayerPoint.review_status == "approved")
        .order_by(SourceDocument.id, DocumentPage.page_number, SourcePrayerPoint.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": str(point.id),
            "text": point.approved_display_text or point.original_source_text,
            "original_source_text": point.original_source_text,
            "scripture_references": point.scripture_references,
            "category_id": str(point.category_id) if point.category_id else None,
            "source_guide": guide.title,
            "source_document": document.title,
            "source_document_id": str(document.id),
            "source_page": page.page_number,
            "version": point.version,
            "content_type": "original",
        }
        for point, page, document in rows
    ]
