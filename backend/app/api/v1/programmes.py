import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser
from app.core.config import Settings, get_settings
from app.db import Database
from app.models import Programme, ProgrammeBatch, ProgrammeDay, ProgrammePrayer
from app.schemas.programmes import (
    BatchRead,
    CompletionUpdate,
    DayDetail,
    DayRead,
    PrayerRead,
    ProgrammeCreate,
    ProgrammeOverview,
    ProgrammeRead,
)
from app.services.programmes import (
    active_batch,
    create_programme,
    mark_batch_failed,
    next_pending_range,
    queue_next_batch,
    retry_batch,
)
from app.workers.celery_app import celery_app

router = APIRouter(prefix="/programmes", tags=["programmes"])


def dispatch_batch(batch_id: str, token: str) -> None:
    celery_app.send_task("prayerpath.process_programme_batch", args=[batch_id, token], retry=False)


def get_batch_dispatcher() -> Callable[[str, str], None]:
    return dispatch_batch


def owned_programme(db: Session, programme_id: uuid.UUID, user_id: uuid.UUID) -> Programme:
    item = db.scalar(
        select(Programme).where(Programme.id == programme_id, Programme.user_id == user_id)
    )
    if item is None:
        raise HTTPException(404, "Programme not found.")
    return item


def owned_day(
    db: Session, programme_id: uuid.UUID, day_number: int, user_id: uuid.UUID, lock: bool = False
) -> ProgrammeDay:
    owned_programme(db, programme_id, user_id)
    query = select(ProgrammeDay).where(
        ProgrammeDay.programme_id == programme_id, ProgrammeDay.day_number == day_number
    )
    item = db.scalar(query.with_for_update() if lock else query)
    if item is None:
        raise HTTPException(404, "Programme day not found.")
    return item


def dispatch_or_fail(
    db: Session,
    batch: ProgrammeBatch,
    token: uuid.UUID | None,
    dispatcher: Callable[[str, str], None],
) -> ProgrammeBatch:
    if token is None:
        return batch
    try:
        dispatcher(str(batch.id), str(token))
    except Exception:
        db.refresh(batch, with_for_update=True)
        if batch.status == "queued" and batch.run_token == token:
            mark_batch_failed(
                db, batch, "The processing queue is unavailable. Start the worker and retry."
            )
        raise HTTPException(503, "The processing queue is unavailable. Please retry.") from None
    db.refresh(batch)
    return batch


@router.get("/limits")
def limits(
    user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> dict[str, int | bool]:
    return {
        "max_days": settings.programme_max_days,
        "max_prayers_per_day": settings.programme_max_prayers_per_day,
        "batch_size": settings.programme_batch_size,
        "ai_generation_available": bool(
            settings.ai_provider in ("json_http", "ollama")
            and settings.ai_extraction_endpoint.startswith("https://")
            and settings.ai_api_key.get_secret_value()
            and settings.ai_model
        ),
    }


@router.post("", response_model=ProgrammeRead, status_code=201)
def create(
    payload: ProgrammeCreate,
    user: CurrentUser,
    db: Database,
    settings: Annotated[Settings, Depends(get_settings)],
    dispatcher: Annotated[Callable[[str, str], None], Depends(get_batch_dispatcher)],
) -> Programme:
    return create_programme(
        db,
        user,
        payload,
        settings.programme_max_days,
        settings.programme_max_prayers_per_day,
        settings.programme_batch_size,
        dispatcher,
    )


@router.get("", response_model=list[ProgrammeRead])
def programmes(
    user: CurrentUser,
    db: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[Programme]:
    return list(
        db.scalars(
            select(Programme)
            .where(Programme.user_id == user.id)
            .order_by(Programme.created_at.desc(), Programme.id.desc())
            .offset(offset)
            .limit(limit)
        )
    )


def build_overview(db: Session, item: Programme) -> ProgrammeOverview:
    days = list(
        db.scalars(
            select(ProgrammeDay)
            .where(ProgrammeDay.programme_id == item.id)
            .order_by(ProgrammeDay.day_number)
        )
    )
    counts = {status: 0 for status in ("pending", "queued", "generating", "ready", "failed")}
    for day in days:
        counts[day.generation_status] += 1
    current = active_batch(db, item.id)
    return ProgrammeOverview(
        programme=ProgrammeRead.model_validate(item),
        days=[DayRead.model_validate(day) for day in days],
        completed_days=sum(day.completed_at is not None for day in days),
        pending_days=counts["pending"],
        queued_days=counts["queued"],
        generating_days=counts["generating"],
        ready_days=counts["ready"],
        failed_days=counts["failed"],
        active_batch=BatchRead.model_validate(current) if current else None,
        can_queue_next=(
            current is None and next_pending_range(db, item.id, item.batch_size) is not None
        ),
    )


@router.get("/{programme_id}", response_model=ProgrammeOverview)
def overview(programme_id: uuid.UUID, user: CurrentUser, db: Database) -> ProgrammeOverview:
    item = owned_programme(db, programme_id, user.id)
    return build_overview(db, item)


@router.get("/{programme_id}/batches", response_model=list[BatchRead])
def batches(programme_id: uuid.UUID, user: CurrentUser, db: Database) -> list[ProgrammeBatch]:
    owned_programme(db, programme_id, user.id)
    return list(
        db.scalars(
            select(ProgrammeBatch)
            .where(ProgrammeBatch.programme_id == programme_id)
            .order_by(ProgrammeBatch.created_at)
        )
    )


@router.post("/{programme_id}/batches/next", response_model=BatchRead, status_code=202)
def next_batch(
    programme_id: uuid.UUID,
    user: CurrentUser,
    db: Database,
    dispatcher: Annotated[Callable[[str, str], None], Depends(get_batch_dispatcher)],
) -> ProgrammeBatch:
    item = owned_programme(db, programme_id, user.id)
    batch, token = queue_next_batch(db, item, user.id)
    return dispatch_or_fail(db, batch, token, dispatcher)


@router.post("/{programme_id}/batches/{batch_id}/retry", response_model=BatchRead)
def retry(
    programme_id: uuid.UUID,
    batch_id: uuid.UUID,
    user: CurrentUser,
    db: Database,
    dispatcher: Annotated[Callable[[str, str], None], Depends(get_batch_dispatcher)],
) -> ProgrammeBatch:
    item = owned_programme(db, programme_id, user.id)
    batch, token = retry_batch(db, item, batch_id, user.id)
    return dispatch_or_fail(db, batch, token, dispatcher)


@router.get("/{programme_id}/days/{day_number}", response_model=DayDetail)
def read_day(
    programme_id: uuid.UUID, day_number: int, user: CurrentUser, db: Database
) -> DayDetail:
    day = owned_day(db, programme_id, day_number, user.id)
    prayers = list(
        db.scalars(
            select(ProgrammePrayer)
            .where(ProgrammePrayer.day_id == day.id)
            .order_by(ProgrammePrayer.position)
        )
    )
    return DayDetail(
        day=DayRead.model_validate(day),
        prayers=[PrayerRead.model_validate(item) for item in prayers],
    )


@router.put("/{programme_id}/days/{day_number}/completion", response_model=DayRead)
def completion(
    programme_id: uuid.UUID,
    day_number: int,
    payload: CompletionUpdate,
    user: CurrentUser,
    db: Database,
) -> ProgrammeDay:
    day = owned_day(db, programme_id, day_number, user.id, lock=True)
    if day.generation_status != "ready":
        raise HTTPException(409, "Only ready days can be marked complete.")
    if payload.completed:
        day.completed_at = day.completed_at or datetime.now(UTC)
    else:
        day.completed_at = None
    db.commit()
    db.refresh(day)
    return day
