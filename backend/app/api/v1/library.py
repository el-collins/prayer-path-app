import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import AdminUser
from app.db import Database
from app.models import (
    AdminAuditLog,
    DocumentPage,
    PrayerCategory,
    PrayerGuide,
    SourceDocument,
    SourcePrayerPoint,
    User,
)
from app.schemas.library import CategoryAdminRead, CategoryWrite, GuideRead, GuideWrite

router = APIRouter(prefix="/admin", tags=["library"])


def point_counts(db: Session, guide_id: uuid.UUID) -> tuple[int, int]:
    rows = db.execute(
        select(SourcePrayerPoint.review_status, func.count())
        .select_from(SourcePrayerPoint)
        .join(DocumentPage)
        .join(SourceDocument)
        .where(SourceDocument.guide_id == guide_id)
        .group_by(SourcePrayerPoint.review_status)
    ).all()
    approved = next((count for status, count in rows if status == "approved"), 0)
    return approved, sum(count for _, count in rows)


def with_point_counts(db: Session, item: PrayerGuide) -> PrayerGuide:
    item.approved_point_count, item.total_point_count = point_counts(db, item.id)  # type: ignore[attr-defined]
    return item


def snapshot(item: PrayerCategory | PrayerGuide) -> dict[str, str]:
    schema = CategoryAdminRead if isinstance(item, PrayerCategory) else GuideRead
    return {key: str(value) for key, value in schema.model_validate(item).model_dump().items()}


def save(
    db: Session,
    user: User,
    item: PrayerCategory | PrayerGuide,
    action: str,
    before: dict[str, str],
) -> None:
    try:
        db.add(item)
        db.flush()
        db.add(
            AdminAuditLog(
                actor_id=user.id,
                action=action,
                target_id=item.id,
                before_data=before,
                after_data=snapshot(item),
            )
        )
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "The record conflicts with an existing category or reference."
        ) from None


@router.get("/categories", response_model=list[CategoryAdminRead])
def categories(user: AdminUser, db: Database) -> list[PrayerCategory]:
    return list(
        db.scalars(
            select(PrayerCategory).order_by(
                PrayerCategory.sort_order,
                PrayerCategory.name,
                PrayerCategory.id,
            )
        )
    )


@router.post("/categories", response_model=CategoryAdminRead, status_code=201)
def create_category(payload: CategoryWrite, user: AdminUser, db: Database) -> PrayerCategory:
    item = PrayerCategory(**payload.model_dump())
    save(db, user, item, "category.created", {})
    return item


@router.put("/categories/{category_id}", response_model=CategoryAdminRead)
def update_category(
    category_id: uuid.UUID,
    payload: CategoryWrite,
    user: AdminUser,
    db: Database,
) -> PrayerCategory:
    item = db.scalar(
        select(PrayerCategory).where(PrayerCategory.id == category_id).with_for_update()
    )
    if item is None:
        raise HTTPException(404, "Category not found.")
    before = snapshot(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    save(db, user, item, "category.updated", before)
    return item


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: uuid.UUID, user: AdminUser, db: Database) -> None:
    item = db.scalar(
        select(PrayerCategory).where(PrayerCategory.id == category_id).with_for_update()
    )
    if item is None:
        raise HTTPException(404, "Category not found.")
    if db.scalar(select(PrayerGuide.id).where(PrayerGuide.category_id == category_id).limit(1)):
        raise HTTPException(
            409,
            "This category still has prayer guides. Reassign or delete those "
            "guides first, or deactivate the category instead.",
        )
    before = snapshot(item)
    db.add(
        AdminAuditLog(
            actor_id=user.id,
            action="category.deleted",
            target_id=item.id,
            before_data=before,
            after_data={},
        )
    )
    db.delete(item)
    db.commit()


@router.get("/guides", response_model=list[GuideRead])
def guides(
    user: AdminUser,
    db: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[PrayerGuide]:
    items = list(
        db.scalars(
            select(PrayerGuide)
            .order_by(
                PrayerGuide.created_at.desc(),
                PrayerGuide.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
    )
    return [with_point_counts(db, item) for item in items]


@router.get("/guides/{guide_id}", response_model=GuideRead)
def guide(guide_id: uuid.UUID, user: AdminUser, db: Database) -> PrayerGuide:
    item = db.get(PrayerGuide, guide_id)
    if item is None:
        raise HTTPException(404, "Guide not found.")
    return with_point_counts(db, item)


def check_category(payload: GuideWrite, db: Session) -> None:
    if payload.category_id is not None and db.get(PrayerCategory, payload.category_id) is None:
        raise HTTPException(422, "Choose an existing category.")


@router.post("/guides", response_model=GuideRead, status_code=201)
def create_guide(payload: GuideWrite, user: AdminUser, db: Database) -> PrayerGuide:
    check_category(payload, db)
    item = PrayerGuide(**payload.model_dump(), created_by=user.id)
    save(db, user, item, "guide.created", {})
    return with_point_counts(db, item)


@router.put("/guides/{guide_id}", response_model=GuideRead)
def update_guide(
    guide_id: uuid.UUID,
    payload: GuideWrite,
    user: AdminUser,
    db: Database,
) -> PrayerGuide:
    item = db.scalar(select(PrayerGuide).where(PrayerGuide.id == guide_id).with_for_update())
    if item is None:
        raise HTTPException(404, "Guide not found.")
    check_category(payload, db)
    before = snapshot(item)
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    save(db, user, item, "guide.updated", before)
    return with_point_counts(db, item)
