from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.dependencies import AdminUser, CurrentUser
from app.db import Database
from app.models import PrayerCategory, User
from app.schemas.accounts import AdminOverview, CategoryRead, UserRead, UserUpdate

router = APIRouter(tags=["accounts"])


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserRead)
def update_me(payload: UserUpdate, user: CurrentUser, db: Database) -> User:
    user.display_name = payload.display_name
    db.commit()
    db.refresh(user)
    return user


@router.get("/categories", response_model=list[CategoryRead])
def categories(user: CurrentUser, db: Database) -> list[PrayerCategory]:
    return list(
        db.scalars(
            select(PrayerCategory)
            .where(PrayerCategory.is_active.is_(True))
            .order_by(PrayerCategory.sort_order, PrayerCategory.name, PrayerCategory.id)
        )
    )


@router.get("/admin/overview", response_model=AdminOverview)
def admin_overview(user: AdminUser, db: Database) -> AdminOverview:
    return AdminOverview(
        user_count=db.scalar(select(func.count()).select_from(User)) or 0,
        active_category_count=db.scalar(
            select(func.count())
            .select_from(PrayerCategory)
            .where(PrayerCategory.is_active.is_(True))
        )
        or 0,
    )
