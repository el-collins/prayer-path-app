import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select

from app.api.dependencies import AdminUser
from app.core.config import Settings, get_settings
from app.db import Database
from app.models import AdminAuditLog, PrayerGuide, SourceDocument
from app.schemas.documents import DocumentRead, DownloadTicket, UploadRequest, UploadTicket
from app.services.storage import Storage

router = APIRouter(prefix="/admin/documents", tags=["documents"])


def staging_key(document: SourceDocument) -> str:
    return f"staging/{document.id}.pdf"


def get_document(db: Database, document_id: uuid.UUID, lock: bool = False) -> SourceDocument:
    query = select(SourceDocument).where(SourceDocument.id == document_id)
    item = db.scalar(query.with_for_update() if lock else query)
    if item is None:
        raise HTTPException(404, "Document not found.")
    return item


@router.get("", response_model=list[DocumentRead])
def documents(
    user: AdminUser,
    db: Database,
    guide_id: uuid.UUID | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[SourceDocument]:
    query = select(SourceDocument)
    if guide_id is not None:
        query = query.where(SourceDocument.guide_id == guide_id)
    return list(
        db.scalars(
            query.order_by(SourceDocument.created_at.desc(), SourceDocument.id.desc())
            .offset(offset)
            .limit(limit)
        )
    )


@router.post("/upload-url", response_model=UploadTicket, status_code=201)
def start_upload(
    payload: UploadRequest,
    user: AdminUser,
    db: Database,
    storage: Storage,
    settings: Annotated[Settings, Depends(get_settings)],
) -> UploadTicket:
    if payload.file_size > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(413, f"PDFs must be at most {settings.max_upload_size_mb} MB.")
    guide = db.get(PrayerGuide, payload.guide_id)
    if guide is None:
        raise HTTPException(404, "Guide not found.")
    if guide.status != "draft":
        raise HTTPException(409, "Only draft guides accept uploads.")
    document_id = uuid.uuid4()
    item = SourceDocument(
        **payload.model_dump(),
        id=document_id,
        r2_object_key=f"originals/{document_id}.pdf",
        uploaded_by=user.id,
        mime_type="application/pdf",
        processing_status="pending_upload",
    )
    url = storage.upload_url(staging_key(item), item.file_size)
    db.add(item)
    db.add(
        AdminAuditLog(
            actor_id=user.id,
            action="document.upload_requested",
            target_id=item.id,
            before_data={},
            after_data={"guide_id": str(item.guide_id), "status": "pending_upload"},
        )
    )
    db.commit()
    db.refresh(item)
    return UploadTicket(document=DocumentRead.model_validate(item), upload_url=url)


@router.get("/{document_id}", response_model=DocumentRead)
def document(document_id: uuid.UUID, user: AdminUser, db: Database) -> SourceDocument:
    return get_document(db, document_id)


@router.post("/{document_id}/upload-url", response_model=UploadTicket)
def retry_upload(
    document_id: uuid.UUID, user: AdminUser, db: Database, storage: Storage
) -> UploadTicket:
    item = get_document(db, document_id)
    if item.processing_status != "pending_upload":
        raise HTTPException(409, "This document has already been uploaded.")
    return UploadTicket(
        document=DocumentRead.model_validate(item),
        upload_url=storage.upload_url(staging_key(item), item.file_size),
    )


@router.post("/{document_id}/complete-upload", response_model=DocumentRead)
def complete_upload(
    document_id: uuid.UUID, user: AdminUser, db: Database, storage: Storage
) -> SourceDocument:
    item = get_document(db, document_id, lock=True)
    if item.processing_status == "uploaded":
        return item
    storage.promote_pdf(staging_key(item), item.r2_object_key, item.file_size)
    item.processing_status = "uploaded"
    db.add(
        AdminAuditLog(
            actor_id=user.id,
            action="document.uploaded",
            target_id=item.id,
            before_data={"status": "pending_upload"},
            after_data={"status": "uploaded"},
        )
    )
    db.commit()
    db.refresh(item)
    # Staging expires by bucket lifecycle. Keep it until expiry so a database
    # commit failure can safely retry the copy without losing the source.
    return item


@router.post("/{document_id}/download-url", response_model=DownloadTicket)
def download(
    document_id: uuid.UUID, user: AdminUser, db: Database, storage: Storage
) -> DownloadTicket:
    item = get_document(db, document_id)
    if item.processing_status != "uploaded":
        raise HTTPException(409, "Complete this upload before downloading.")
    return DownloadTicket(
        download_url=storage.download_url(item.r2_object_key, item.original_filename)
    )
