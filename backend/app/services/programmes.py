import hashlib
import logging
import random
import secrets
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import (
    DocumentPage,
    PrayerCategory,
    PrayerGuide,
    Programme,
    ProgrammeBatch,
    ProgrammeDay,
    ProgrammeExport,
    ProgrammePlanPrayer,
    ProgrammePrayer,
    SourceDocument,
    SourcePrayerPoint,
    User,
)
from app.schemas.programmes import ProgrammeCreate
from app.services.export_render import DayExport, render_docx, render_pdf
from app.services.generation.generator import (
    PROMPT_VERSION,
    GenerationContext,
    GenerationError,
    PrayerGenerator,
    get_generator,
)
from app.services.storage import DocumentStorage, get_document_storage

logger = logging.getLogger(__name__)

BATCH_LEASE_MINUTES = 10
EXPORT_LEASE_MINUTES = 10


@dataclass(frozen=True)
class Candidate:
    point: SourcePrayerPoint
    page: DocumentPage
    document: SourceDocument
    guide: PrayerGuide


def plan_points(
    candidates: list[Candidate], count: int, strategy: str, seed: str
) -> list[Candidate]:
    # Shuffling a stable input makes the seed reproducible; persisted snapshots remain canonical.
    pool = sorted(candidates, key=lambda item: str(item.point.id))
    random.Random(seed).shuffle(pool)
    unique = []
    seen_display: set[str] = set()
    seen_source: set[str] = set()
    for item in pool:
        display = " ".join(
            (item.point.approved_display_text or item.point.original_source_text).split()
        ).casefold()
        source = " ".join(item.point.original_source_text.split()).casefold()
        if display not in seen_display and source not in seen_source:
            unique.append(item)
            seen_display.add(display)
            seen_source.add(source)
    if len(unique) < count:
        raise HTTPException(
            422,
            f"This programme needs {count} distinct approved prayers, "
            f"but the selected guides have {len(unique)}. "
            "Choose more guides or reduce days or prayers per day.",
        )
    if strategy == "random":
        return unique[:count]
    guides: Counter[uuid.UUID] = Counter()
    categories: Counter[uuid.UUID | None] = Counter()
    planned = []
    for _ in range(count):
        chosen = min(
            unique, key=lambda item: (guides[item.guide.id], categories[item.point.category_id])
        )
        unique.remove(chosen)
        guides[chosen.guide.id] += 1
        categories[chosen.point.category_id] += 1
        planned.append(chosen)
    return planned


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def lease_active(batch: ProgrammeBatch) -> bool:
    return bool(batch.lease_until and utc(batch.lease_until) > datetime.now(UTC))


def active_batch(db: Session, programme_id: uuid.UUID) -> ProgrammeBatch | None:
    """The most recent batch still needing attention: queued, running or failed.

    A failed batch must be explicitly retried before a later one can be queued,
    so this also doubles as the "something is unresolved" check. Callers that
    mutate state lock the parent Programme row first to serialize concurrent
    requests, so this query itself does not take a row lock."""
    return db.scalar(
        select(ProgrammeBatch)
        .where(ProgrammeBatch.programme_id == programme_id)
        .where(ProgrammeBatch.status != "completed")
        .order_by(ProgrammeBatch.created_at.desc())
    )


def mark_batch_failed(db: Session, batch: ProgrammeBatch, message: str) -> None:
    batch.status, batch.lease_until, batch.error_message = "failed", None, message
    for day in db.scalars(
        select(ProgrammeDay)
        .where(ProgrammeDay.programme_id == batch.programme_id)
        .where(ProgrammeDay.day_number.between(batch.start_day, batch.end_day))
        .where(ProgrammeDay.generation_status != "ready")
        .with_for_update()
    ):
        day.generation_status, day.error_message = "failed", message
    db.commit()


def queue_batch(
    db: Session, programme: Programme, start_day: int, end_day: int, requested_by: uuid.UUID
) -> tuple[ProgrammeBatch, uuid.UUID]:
    token = uuid.uuid4()
    batch = ProgrammeBatch(
        programme_id=programme.id,
        start_day=start_day,
        end_day=end_day,
        status="queued",
        run_token=token,
        lease_until=datetime.now(UTC) + timedelta(minutes=BATCH_LEASE_MINUTES),
        requested_by=requested_by,
    )
    db.add(batch)
    db.flush()
    for day in db.scalars(
        select(ProgrammeDay)
        .where(ProgrammeDay.programme_id == programme.id)
        .where(ProgrammeDay.day_number.between(start_day, end_day))
        .with_for_update()
    ):
        day.generation_status, day.error_message = "queued", None
    db.commit()
    db.refresh(batch)
    return batch, token


def next_pending_range(
    db: Session, programme_id: uuid.UUID, batch_size: int
) -> tuple[int, int] | None:
    pending = list(
        db.scalars(
            select(ProgrammeDay.day_number)
            .where(ProgrammeDay.programme_id == programme_id)
            .where(ProgrammeDay.generation_status == "pending")
            .order_by(ProgrammeDay.day_number)
        )
    )
    if not pending:
        return None
    count = min(batch_size, len(pending))
    return pending[0], pending[count - 1]


def queue_next_batch(
    db: Session, programme: Programme, requested_by: uuid.UUID
) -> tuple[ProgrammeBatch, uuid.UUID | None]:
    # Serialize concurrent next-batch requests for the same programme.
    db.scalar(select(Programme).where(Programme.id == programme.id).with_for_update())
    current = active_batch(db, programme.id)
    if current is not None:
        return current, None
    span = next_pending_range(db, programme.id, programme.batch_size)
    if span is None:
        raise HTTPException(409, "No pending days remain to generate.")
    return queue_batch(db, programme, span[0], span[1], requested_by)


def retry_batch(
    db: Session, programme: Programme, batch_id: uuid.UUID, requested_by: uuid.UUID
) -> tuple[ProgrammeBatch, uuid.UUID | None]:
    db.scalar(select(Programme).where(Programme.id == programme.id).with_for_update())
    batch = db.scalar(
        select(ProgrammeBatch)
        .where(ProgrammeBatch.id == batch_id, ProgrammeBatch.programme_id == programme.id)
        .with_for_update()
    )
    if batch is None:
        raise HTTPException(404, "Batch not found.")
    if batch.status == "queued" or (batch.status == "running" and lease_active(batch)):
        return batch, None
    if batch.status == "completed":
        raise HTTPException(409, "This batch already completed.")
    token = uuid.uuid4()
    batch.status, batch.run_token, batch.error_message = "queued", token, None
    batch.lease_until = datetime.now(UTC) + timedelta(minutes=BATCH_LEASE_MINUTES)
    for day in db.scalars(
        select(ProgrammeDay)
        .where(ProgrammeDay.programme_id == programme.id)
        .where(ProgrammeDay.day_number.between(batch.start_day, batch.end_day))
        .where(ProgrammeDay.generation_status != "ready")
        .with_for_update()
    ):
        day.generation_status, day.error_message = "queued", None
    batch.requested_by = requested_by
    db.commit()
    db.refresh(batch)
    return batch, token


def create_programme(
    db: Session,
    user: User,
    payload: ProgrammeCreate,
    max_days: int,
    max_prayers: int,
    batch_size: int,
    dispatcher: Callable[[str, str], None] | None = None,
) -> Programme:
    fingerprint = hashlib.sha256(
        payload.model_dump_json(exclude={"request_id"}).encode()
    ).hexdigest()
    # Serialize creation per user, including requests that arrive together after a retry.
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    existing = db.scalar(
        select(Programme).where(
            Programme.user_id == user.id, Programme.request_id == payload.request_id
        )
    )
    if existing:
        if existing.request_hash != fingerprint:
            raise HTTPException(
                409,
                "This creation request was already used with different settings. "
                "Start a new programme.",
            )
        return existing
    if payload.total_days > max_days or payload.prayers_per_day > max_prayers:
        raise HTTPException(
            422, f"Choose at most {max_days} days and {max_prayers} prayers per day."
        )
    guides = list(
        db.scalars(
            select(PrayerGuide)
            .where(PrayerGuide.id.in_(payload.guide_ids), PrayerGuide.status == "published")
            .order_by(PrayerGuide.id)
            .with_for_update()
        )
    )
    if len(guides) != len(payload.guide_ids):
        raise HTTPException(
            422, "One or more selected guides are no longer published. Refresh the guide list."
        )
    rows = db.execute(
        select(SourcePrayerPoint, DocumentPage, SourceDocument, PrayerGuide)
        .join(DocumentPage, DocumentPage.id == SourcePrayerPoint.page_id)
        .join(SourceDocument, SourceDocument.id == DocumentPage.document_id)
        .join(PrayerGuide, PrayerGuide.id == SourceDocument.guide_id)
        .where(PrayerGuide.id.in_(payload.guide_ids), SourcePrayerPoint.review_status == "approved")
        .order_by(SourcePrayerPoint.id)
        .with_for_update(of=SourcePrayerPoint)
    )
    candidates = [Candidate(point, page, document, guide) for point, page, document, guide in rows]
    seed = secrets.token_hex(16)
    selected = plan_points(
        candidates,
        payload.total_days * payload.prayers_per_day,
        payload.distribution_strategy,
        seed,
    )
    category_names = dict(db.execute(select(PrayerCategory.id, PrayerCategory.name)).all())
    programme = Programme(
        user_id=user.id,
        request_id=payload.request_id,
        request_hash=fingerprint,
        name=payload.name,
        total_days=payload.total_days,
        prayers_per_day=payload.prayers_per_day,
        generation_mode=payload.generation_mode,
        topic=payload.topic,
        distribution_strategy=payload.distribution_strategy,
        plan_seed=seed,
        batch_size=batch_size,
        guide_snapshots=[{"id": str(guide.id), "title": guide.title} for guide in guides],
    )
    db.add(programme)
    db.flush()
    for number in range(1, payload.total_days + 1):
        day = ProgrammeDay(programme_id=programme.id, day_number=number)
        db.add(day)
        db.flush()
        start = (number - 1) * payload.prayers_per_day
        for position, item in enumerate(selected[start : start + payload.prayers_per_day], 1):
            point = item.point
            db.add(
                ProgrammePlanPrayer(
                    programme_id=programme.id,
                    day_id=day.id,
                    position=position,
                    source_point_id=point.id,
                    source_version=point.version,
                    text_snapshot=point.approved_display_text or point.original_source_text,
                    original_source_text=point.original_source_text,
                    source_guide_title=item.guide.title,
                    source_document_title=item.document.title,
                    source_document_id=item.document.id,
                    source_page=item.page.page_number,
                    category_name=(
                        category_names.get(point.category_id)
                        if point.category_id is not None
                        else None
                    ),
                    scripture_references=list(point.scripture_references),
                )
            )
    db.commit()
    db.refresh(programme)
    batch, token = queue_batch(db, programme, 1, min(batch_size, programme.total_days), user.id)
    if dispatcher is not None:
        try:
            dispatcher(str(batch.id), str(token))
        except Exception:
            # The programme and its plan are already durably saved; only the first
            # batch's dispatch failed. Leave it retriable instead of failing creation.
            db.refresh(batch, with_for_update=True)
            if batch.status == "queued" and batch.run_token == token:
                mark_batch_failed(
                    db, batch, "The processing queue is unavailable. Start the worker and retry."
                )
    db.refresh(programme)
    return programme


def owned_batch(db: Session, batch_id: uuid.UUID, token: uuid.UUID) -> ProgrammeBatch | None:
    batch = db.scalar(
        select(ProgrammeBatch).where(ProgrammeBatch.id == batch_id).with_for_update()
    )
    return batch if batch and batch.run_token == token and batch.status == "running" else None


def is_ai_slot(generation_mode: str, day_number: int, position: int, prayers_per_day: int) -> bool:
    if generation_mode == "ai_assisted":
        return True
    if generation_mode != "hybrid":
        return False
    # Alternate across the whole programme, not within each day, so a hybrid
    # programme with few prayers per day still mixes original and AI content.
    global_index = (day_number - 1) * prayers_per_day + (position - 1)
    return global_index % 2 == 1


def merge_usage(
    existing: dict[str, int] | None, addition: dict[str, int] | None
) -> dict[str, int] | None:
    if addition is None:
        return existing
    merged = dict(existing or {})
    for key, value in addition.items():
        merged[key] = merged.get(key, 0) + value
    return merged


def materialize_day(
    db: Session,
    day: ProgrammeDay,
    generation_mode: str,
    topic: str | None,
    prayers_per_day: int,
    generator: PrayerGenerator | None,
) -> dict[str, int] | None:
    existing = set(
        db.scalars(
            select(ProgrammePrayer.position).where(ProgrammePrayer.day_id == day.id)
        )
    )
    plan_rows = [
        row
        for row in db.scalars(
            select(ProgrammePlanPrayer)
            .where(ProgrammePlanPrayer.day_id == day.id)
            .order_by(ProgrammePlanPrayer.position)
        )
        if row.position not in existing
    ]
    ai_rows = [
        row
        for row in plan_rows
        if is_ai_slot(generation_mode, day.day_number, row.position, prayers_per_day)
    ]
    generated: dict[int, tuple[str, list[str]]] = {}
    usage = None
    if ai_rows:
        if generator is None:
            raise GenerationError("AI generation is not configured for this programme.")
        contexts = [
            GenerationContext(
                text=row.text_snapshot,
                scripture_references=list(row.scripture_references),
                guide_title=row.source_guide_title,
            )
            for row in ai_rows
        ]
        result = generator.generate(contexts, topic)
        generated = {
            row.position: (item.text, item.scripture_references)
            for row, item in zip(ai_rows, result.items, strict=True)
        }
        usage = getattr(generator, "last_usage", None)
    for row in plan_rows:
        if row.position in generated:
            text, scripture_references = generated[row.position]
            db.add(
                ProgrammePrayer(
                    programme_id=row.programme_id,
                    day_id=row.day_id,
                    position=row.position,
                    text_snapshot=text,
                    original_source_text=row.original_source_text,
                    source_guide_title=row.source_guide_title,
                    source_document_title=row.source_document_title,
                    source_document_id=row.source_document_id,
                    source_page=row.source_page,
                    category_name=row.category_name,
                    scripture_references=scripture_references,
                    content_type="ai_generated",
                    context_source_point_id=row.source_point_id,
                    ai_provider=generator.provider if generator else None,
                    ai_model=generator.model if generator else None,
                    prompt_version=PROMPT_VERSION,
                )
            )
        else:
            db.add(
                ProgrammePrayer(
                    programme_id=row.programme_id,
                    day_id=row.day_id,
                    position=row.position,
                    source_point_id=row.source_point_id,
                    source_version=row.source_version,
                    text_snapshot=row.text_snapshot,
                    original_source_text=row.original_source_text,
                    source_guide_title=row.source_guide_title,
                    source_document_title=row.source_document_title,
                    source_document_id=row.source_document_id,
                    source_page=row.source_page,
                    category_name=row.category_name,
                    scripture_references=list(row.scripture_references),
                    content_type=row.content_type,
                )
            )
    return usage


def run_batch(engine: Engine, settings: Settings, batch_id: uuid.UUID, token: uuid.UUID) -> None:
    with Session(engine) as db:
        batch = db.scalar(
            select(ProgrammeBatch).where(ProgrammeBatch.id == batch_id).with_for_update()
        )
        if not batch or batch.status != "queued" or batch.run_token != token:
            return
        batch.status = "running"
        batch.attempt_count += 1
        batch.lease_until = datetime.now(UTC) + timedelta(minutes=BATCH_LEASE_MINUTES)
        programme_id, start_day, end_day = batch.programme_id, batch.start_day, batch.end_day
        mode, topic, prayers_per_day = db.execute(
            select(Programme.generation_mode, Programme.topic, Programme.prayers_per_day).where(
                Programme.id == programme_id
            )
        ).one()
        db.commit()
    try:
        # Built once per batch run, and only when a day actually needs it, so an
        # original-compilation programme never requires AI configuration at all.
        generator = get_generator(settings) if mode != "original" else None
        materialized_any = False
        for day_number in range(start_day, end_day + 1):
            with Session(engine) as db:
                batch = owned_batch(db, batch_id, token)
                if batch is None:
                    return
                day = db.scalar(
                    select(ProgrammeDay)
                    .where(
                        ProgrammeDay.programme_id == programme_id,
                        ProgrammeDay.day_number == day_number,
                    )
                    .with_for_update()
                )
                if day is None or day.generation_status == "ready":
                    continue
                day.generation_status, day.error_message = "generating", None
                db.commit()
            with Session(engine) as db:
                batch = owned_batch(db, batch_id, token)
                if batch is None:
                    return
                day = db.scalar(
                    select(ProgrammeDay)
                    .where(
                        ProgrammeDay.programme_id == programme_id,
                        ProgrammeDay.day_number == day_number,
                    )
                    .with_for_update()
                )
                if day is None:
                    continue
                usage = materialize_day(db, day, mode, topic, prayers_per_day, generator)
                batch.ai_usage = merge_usage(batch.ai_usage, usage)
                day.generation_status, day.error_message = "ready", None
                batch.lease_until = datetime.now(UTC) + timedelta(minutes=BATCH_LEASE_MINUTES)
                materialized_any = True
                db.commit()
        with Session(engine) as db:
            batch = owned_batch(db, batch_id, token)
            if batch is None:
                return
            batch.status, batch.lease_until = "completed", None
            if materialized_any:
                programme = db.get(Programme, programme_id)
                if programme is not None:
                    programme.content_version += 1
            db.commit()
    except Exception as error:
        logger.error(
            "programme_batch_failed batch_id=%s error_type=%s", batch_id, type(error).__name__
        )
        with Session(engine) as db:
            batch = db.scalar(
                select(ProgrammeBatch).where(ProgrammeBatch.id == batch_id).with_for_update()
            )
            if batch is not None and batch.run_token == token:
                message = "Generation failed. Retry this batch."
                mark_batch_failed(db, batch, message)


def validate_export_scope(
    programme: Programme, scope: str, selected_days: list[int] | None
) -> None:
    if scope == "selected_days":
        if not selected_days:
            raise HTTPException(422, "Select at least one day to export.")
        invalid = [day for day in selected_days if day < 1 or day > programme.total_days]
        if invalid:
            raise HTTPException(422, "Selected days must exist in this programme.")
    elif selected_days:
        raise HTTPException(422, "Selected days only apply to a selected-days export.")


def lease_active_export(export: ProgrammeExport) -> bool:
    return bool(export.lease_until and utc(export.lease_until) > datetime.now(UTC))


def ready_day_numbers(db: Session, programme_id: uuid.UUID) -> list[int]:
    return list(
        db.scalars(
            select(ProgrammeDay.day_number)
            .where(ProgrammeDay.programme_id == programme_id)
            .where(ProgrammeDay.generation_status == "ready")
            .order_by(ProgrammeDay.day_number)
        )
    )


def resolve_export_days(
    db: Session, programme: Programme, scope: str, selected_days: list[int] | None
) -> tuple[list[int], str | None]:
    ready = set(ready_day_numbers(db, programme.id))
    requested = (
        list(range(1, programme.total_days + 1)) if scope == "full" else sorted(selected_days or [])
    )
    included = [day for day in requested if day in ready]
    note = None
    if len(included) < len(requested):
        note = "This export contains only the days that were ready when it was generated."
    return included, note


def find_reusable_export(
    db: Session, programme: Programme, format: str, scope: str, selected_days: list[int] | None
) -> ProgrammeExport | None:
    normalized = sorted(selected_days) if selected_days else None
    for export in db.scalars(
        select(ProgrammeExport)
        .where(ProgrammeExport.programme_id == programme.id)
        .where(ProgrammeExport.format == format)
        .where(ProgrammeExport.scope == scope)
        .where(ProgrammeExport.status == "completed")
        .where(ProgrammeExport.content_version == programme.content_version)
        .order_by(ProgrammeExport.created_at.desc())
    ):
        if (sorted(export.selected_days) if export.selected_days else None) == normalized:
            return export
    return None


def queue_export(
    db: Session,
    programme: Programme,
    format: str,
    scope: str,
    selected_days: list[int] | None,
    requested_by: uuid.UUID,
) -> tuple[ProgrammeExport, uuid.UUID | None]:
    validate_export_scope(programme, scope, selected_days)
    # Serialize concurrent export requests for the same programme.
    db.scalar(select(Programme).where(Programme.id == programme.id).with_for_update())
    reusable = find_reusable_export(db, programme, format, scope, selected_days)
    if reusable is not None:
        return reusable, None
    token = uuid.uuid4()
    export = ProgrammeExport(
        programme_id=programme.id,
        requested_by=requested_by,
        format=format,
        scope=scope,
        selected_days=sorted(selected_days) if selected_days else None,
        content_version=programme.content_version,
        status="queued",
        run_token=token,
        lease_until=datetime.now(UTC) + timedelta(minutes=EXPORT_LEASE_MINUTES),
    )
    db.add(export)
    db.commit()
    db.refresh(export)
    return export, token


def owned_export(db: Session, export_id: uuid.UUID, token: uuid.UUID) -> ProgrammeExport | None:
    export = db.scalar(
        select(ProgrammeExport).where(ProgrammeExport.id == export_id).with_for_update()
    )
    return export if export and export.run_token == token and export.status == "running" else None


def mark_export_failed(db: Session, export: ProgrammeExport, message: str) -> None:
    export.status, export.lease_until, export.error_message = "failed", None, message
    db.commit()


def retry_export(
    db: Session, programme: Programme, export_id: uuid.UUID, requested_by: uuid.UUID
) -> tuple[ProgrammeExport, uuid.UUID | None]:
    db.scalar(select(Programme).where(Programme.id == programme.id).with_for_update())
    export = db.scalar(
        select(ProgrammeExport)
        .where(ProgrammeExport.id == export_id, ProgrammeExport.programme_id == programme.id)
        .with_for_update()
    )
    if export is None:
        raise HTTPException(404, "Export not found.")
    if export.status == "queued" or (export.status == "running" and lease_active_export(export)):
        return export, None
    if export.status == "completed":
        raise HTTPException(409, "This export already completed.")
    token = uuid.uuid4()
    export.status, export.run_token, export.error_message = "queued", token, None
    export.lease_until = datetime.now(UTC) + timedelta(minutes=EXPORT_LEASE_MINUTES)
    export.requested_by = requested_by
    db.commit()
    db.refresh(export)
    return export, token


def run_export(
    engine: Engine,
    settings: Settings,
    export_id: uuid.UUID,
    token: uuid.UUID,
    storage: DocumentStorage | None = None,
) -> None:
    with Session(engine) as db:
        export = db.scalar(
            select(ProgrammeExport).where(ProgrammeExport.id == export_id).with_for_update()
        )
        if not export or export.status != "queued" or export.run_token != token:
            return
        export.status = "running"
        export.attempt_count += 1
        export.lease_until = datetime.now(UTC) + timedelta(minutes=EXPORT_LEASE_MINUTES)
        programme_id = export.programme_id
        db.commit()
    try:
        with Session(engine) as db:
            export = owned_export(db, export_id, token)
            if export is None:
                return
            programme = db.get(Programme, programme_id)
            if programme is None:
                return
            included, note = resolve_export_days(db, programme, export.scope, export.selected_days)
            if not included:
                mark_export_failed(
                    db,
                    export,
                    "No requested days have been generated yet. Retry once more are ready.",
                )
                return
            days: list[DayExport] = []
            for day in db.scalars(
                select(ProgrammeDay)
                .where(ProgrammeDay.programme_id == programme_id)
                .where(ProgrammeDay.day_number.in_(included))
                .order_by(ProgrammeDay.day_number)
            ):
                prayers = list(
                    db.scalars(
                        select(ProgrammePrayer)
                        .where(ProgrammePrayer.day_id == day.id)
                        .order_by(ProgrammePrayer.position)
                    )
                )
                days.append((day, prayers))
            data = (
                render_pdf(programme, days, note)
                if export.format == "pdf"
                else render_docx(programme, days, note)
            )
            content_type = (
                "application/pdf"
                if export.format == "pdf"
                else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )
            key = f"programme-exports/{programme_id}/{export_id}.{export.format}"
            storage = storage or get_document_storage(settings)
            storage.upload_bytes(key, data, content_type)
            export.r2_object_key = key
            export.file_size = len(data)
            export.status, export.lease_until = "completed", None
            db.commit()
    except Exception as error:
        logger.error(
            "programme_export_failed export_id=%s error_type=%s", export_id, type(error).__name__
        )
        with Session(engine) as db:
            export = db.scalar(
                select(ProgrammeExport).where(ProgrammeExport.id == export_id).with_for_update()
            )
            if export is not None and export.run_token == token:
                mark_export_failed(db, export, "Export generation failed. Retry this export.")


def set_archived(db: Session, programme: Programme, archived: bool) -> Programme:
    programme.archived_at = datetime.now(UTC) if archived else None
    db.commit()
    db.refresh(programme)
    return programme


def delete_programme(db: Session, programme: Programme) -> None:
    # Deletes only this programme's own rows. Source prayer points and source
    # documents are owned by guides, never by a programme, so they are untouched.
    programme_id = programme.id
    db.execute(delete(ProgrammePrayer).where(ProgrammePrayer.programme_id == programme_id))
    db.execute(delete(ProgrammePlanPrayer).where(ProgrammePlanPrayer.programme_id == programme_id))
    db.execute(delete(ProgrammeExport).where(ProgrammeExport.programme_id == programme_id))
    db.execute(delete(ProgrammeBatch).where(ProgrammeBatch.programme_id == programme_id))
    db.execute(delete(ProgrammeDay).where(ProgrammeDay.programme_id == programme_id))
    db.delete(programme)
    db.commit()
