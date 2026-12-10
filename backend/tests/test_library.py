import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_accounts import accounts as library_accounts  # noqa: F401
from test_accounts import headers

from app.models import AdminAuditLog, User


@pytest.fixture
def admin(library_accounts):  # noqa: F811
    client, engine, _ = library_accounts
    client.get("/api/v1/me", headers=headers())
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.firebase_uid == "alice"))
        user.role = "admin"
        db.commit()
    return client, engine


def test_library_requires_admin(library_accounts):  # noqa: F811
    client, _, _ = library_accounts
    for path in ["categories", "guides", f"guides/{uuid.uuid4()}"]:
        assert client.get(f"/api/v1/admin/{path}").status_code == 401
        assert client.get(f"/api/v1/admin/{path}", headers=headers()).status_code == 403
    for kind, body in [
        ("categories", {"name": "Faith", "slug": "faith"}),
        ("guides", {"title": "Faith"}),
    ]:
        assert client.post(f"/api/v1/admin/{kind}", headers=headers(), json=body).status_code == 403
        assert (
            client.put(
                f"/api/v1/admin/{kind}/{uuid.uuid4()}", headers=headers(), json=body
            ).status_code
            == 403
        )


def test_category_duplicate_and_deactivation_preserve_guide(admin):
    client, engine = admin
    body = {"name": "Faith", "slug": "faith"}
    response = client.post("/api/v1/admin/categories", headers=headers(), json=body)
    assert response.status_code == 201
    category = response.json()
    assert client.post("/api/v1/admin/categories", headers=headers(), json=body).status_code == 409
    guide = client.post(
        "/api/v1/admin/guides",
        headers=headers(),
        json={"title": "Daily", "category_id": category["id"]},
    ).json()
    response = client.put(
        f"/api/v1/admin/categories/{category['id']}",
        headers=headers(),
        json={**body, "is_active": False},
    )
    assert response.status_code == 200
    assert client.get("/api/v1/categories", headers=headers()).json() == []
    assert len(client.get("/api/v1/admin/categories", headers=headers()).json()) == 1
    assert (
        client.get(f"/api/v1/admin/guides/{guide['id']}", headers=headers()).json()["category_id"]
        == category["id"]
    )
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AdminAuditLog)) == 3


def test_category_delete_is_blocked_while_a_guide_references_it_then_succeeds(admin):
    client, engine = admin
    category = client.post(
        "/api/v1/admin/categories", headers=headers(), json={"name": "Faith", "slug": "faith"}
    ).json()
    guide = client.post(
        "/api/v1/admin/guides",
        headers=headers(),
        json={"title": "Daily", "category_id": category["id"]},
    ).json()
    response = client.delete(f"/api/v1/admin/categories/{category['id']}", headers=headers())
    assert response.status_code == 409
    assert "still has prayer guides" in response.json()["detail"]
    client.put(
        f"/api/v1/admin/guides/{guide['id']}",
        headers=headers(),
        json={"title": "Daily", "category_id": None},
    )
    response = client.delete(f"/api/v1/admin/categories/{category['id']}", headers=headers())
    assert response.status_code == 204
    assert client.get("/api/v1/admin/categories", headers=headers()).json() == []
    missing = client.delete(f"/api/v1/admin/categories/{uuid.uuid4()}", headers=headers())
    assert missing.status_code == 404
    with Session(engine) as db:
        audit = db.scalar(select(AdminAuditLog).where(AdminAuditLog.action == "category.deleted"))
        assert audit.before_data["slug"] == "faith"


def test_guides_edit_archive_validation_and_pagination(admin):
    client, engine = admin
    response = client.post(
        "/api/v1/admin/guides",
        headers=headers(),
        json={"title": "  Daily Prayer  ", "publication_date": "2026-12-09"},
    )
    assert response.status_code == 201
    guide = response.json()
    assert guide["title"] == "Daily Prayer"
    response = client.put(
        f"/api/v1/admin/guides/{guide['id']}",
        headers=headers(),
        json={"title": "Revised", "status": "archived"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "archived"
    assert client.get("/api/v1/admin/guides?limit=1&offset=1", headers=headers()).json() == []
    for body in [
        {"title": " "},
        {"title": "x", "category_id": str(uuid.uuid4())},
        {"title": "x", "status": "published"},
        {"title": "x", "created_by": str(uuid.uuid4())},
    ]:
        assert client.post("/api/v1/admin/guides", headers=headers(), json=body).status_code == 422
    assert client.get("/api/v1/admin/guides?limit=101", headers=headers()).status_code == 422
    assert client.get(f"/api/v1/admin/guides/{uuid.uuid4()}", headers=headers()).status_code == 404
    with Session(engine) as db:
        audit = db.scalar(select(AdminAuditLog).where(AdminAuditLog.action == "guide.updated"))
        assert audit.before_data["title"] == "Daily Prayer"
        assert audit.after_data["status"] == "archived"
