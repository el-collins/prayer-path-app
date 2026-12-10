from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.bootstrap_admin import bootstrap_superadmin
from app.core.config import Settings
from app.db import get_session
from app.main import create_app
from app.models import AdminAuditLog, Base, PrayerCategory, User
from app.services.identity import (
    FirebaseIdentityVerifier,
    IdentityUnavailable,
    InvalidIdentity,
    VerifiedIdentity,
    get_identity_verifier,
)


@pytest.fixture
def accounts():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    application = create_app(Settings(_env_file=None))
    verifier = Mock()

    def verify(token):
        if token == "invalid":
            raise InvalidIdentity
        if token == "outage":
            raise IdentityUnavailable
        return VerifiedIdentity(token, f"{token}@example.test", True, "Original name")

    verifier.verify.side_effect = verify

    def session():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    application.dependency_overrides[get_session] = session
    application.dependency_overrides[get_identity_verifier] = lambda: verifier
    with TestClient(application) as client:
        yield client, engine, verifier
    engine.dispose()


def headers(uid="alice"):
    return {"Authorization": f"Bearer {uid}"}


@pytest.mark.parametrize("authorization", [None, "Basic abc", "Bearer", "Bearer invalid"])
def test_missing_and_invalid_tokens_rejected(accounts, authorization):
    client, engine, _ = accounts
    response = client.get(
        "/api/v1/me", headers={"Authorization": authorization} if authorization else {}
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0


def test_provider_outage_is_not_a_login_or_provisioning_success(accounts):
    client, engine, _ = accounts
    assert client.get("/api/v1/me", headers=headers("outage")).status_code == 503
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0


def test_provisioning_is_idempotent_and_profiles_are_owned(accounts):
    client, engine, _ = accounts
    alice = client.get("/api/v1/me", headers=headers()).json()
    bob = client.get("/api/v1/me", headers=headers("bob")).json()
    assert alice["id"] != bob["id"]
    assert alice["role"] == "user"
    assert "firebase_uid" not in alice
    response = client.patch("/api/v1/me", headers=headers(), json={"display_name": "  Alice  "})
    assert response.status_code == 200
    assert response.json()["display_name"] == "Alice"
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/api/v1/me", headers=headers()).json()["display_name"] == "Alice"
    assert (
        client.get("/api/v1/me", headers=headers("bob")).json()["display_name"] == "Original name"
    )
    assert client.get(f"/api/v1/users/{bob['id']}", headers=headers()).status_code == 404
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 2


@pytest.mark.parametrize(
    "extra",
    [
        {"role": "superadmin"},
        {"is_active": True},
        {"firebase_uid": "bob"},
        {"id": "bob"},
        {"email": "owner@example.test"},
    ],
)
def test_profile_cannot_change_identity_role_or_owner(accounts, extra):
    client, _, _ = accounts
    response = client.patch(
        "/api/v1/me", headers=headers(), json={"display_name": "Alice", **extra}
    )
    assert response.status_code == 422
    assert client.get("/api/v1/me", headers=headers()).json()["role"] == "user"


@pytest.mark.parametrize("name", ["", "   ", "x" * 101, None])
def test_profile_name_validation(accounts, name):
    client, _, _ = accounts
    assert (
        client.patch("/api/v1/me", headers=headers(), json={"display_name": name}).status_code
        == 422
    )


def test_admin_roles_are_read_from_database_on_every_request(accounts):
    client, engine, _ = accounts
    assert client.get("/api/v1/admin/overview", headers=headers()).status_code == 403
    with Session(engine) as db:
        user = db.scalar(select(User))
        user.role = "admin"
        db.commit()
    assert client.get("/api/v1/admin/overview", headers=headers()).json()["user_count"] == 1
    with Session(engine) as db:
        db.scalar(select(User)).role = "user"
        db.commit()
    assert client.get("/api/v1/admin/overview", headers=headers()).status_code == 403


def test_inactive_accounts_are_blocked_and_email_verification_is_required_for_admin(accounts):
    client, engine, verifier = accounts
    client.get("/api/v1/me", headers=headers())
    with Session(engine) as db:
        user = db.scalar(select(User))
        user.is_active = False
        db.commit()
    assert client.get("/api/v1/me", headers=headers()).status_code == 403
    with Session(engine) as db:
        user = db.scalar(select(User))
        user.is_active, user.role = True, "admin"
        db.commit()
    verifier.verify.side_effect = lambda _: VerifiedIdentity("alice", email_verified=False)
    assert client.get("/api/v1/admin/overview", headers=headers()).status_code == 403


def test_only_active_categories_are_listed_in_order(accounts):
    client, engine, _ = accounts
    with Session(engine) as db:
        db.add_all(
            [
                PrayerCategory(name="Second", slug="second", sort_order=2),
                PrayerCategory(name="First", slug="first", sort_order=1),
                PrayerCategory(name="Hidden", slug="hidden", is_active=False),
            ]
        )
        db.commit()
    assert client.get("/api/v1/categories").status_code == 401
    result = client.get("/api/v1/categories", headers=headers()).json()
    assert [category["slug"] for category in result] == ["first", "second"]


def test_bootstrap_is_one_time_and_audited(accounts):
    client, engine, _ = accounts
    client.get("/api/v1/me", headers=headers())
    with Session(engine) as db:
        bootstrap_superadmin(db, "alice")
        assert db.scalar(select(User)).role == "superadmin"
        audit = db.scalar(select(AdminAuditLog))
        assert audit.actor_id is None
        assert audit.before_data == {"role": "user"}
        assert audit.after_data == {"role": "superadmin"}
        with pytest.raises(ValueError, match="already exists"):
            bootstrap_superadmin(db, "alice")


def test_cors_permits_authenticated_profile_updates(accounts):
    client, _, _ = accounts
    response = client.options(
        "/api/v1/me",
        headers={
            "Origin": "http://localhost:8081",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200


def test_firebase_adapter_checks_revocation_and_ignores_role_claims():
    verifier = FirebaseIdentityVerifier(Settings(_env_file=None, firebase_project_id="example"))
    with (
        patch("app.services.identity.firebase_app", return_value=Mock()) as application,
        patch(
            "app.services.identity.auth.verify_id_token",
            return_value={"uid": "alice", "email_verified": True, "role": "superadmin"},
        ) as verify,
    ):
        identity = verifier.verify("token")
        assert identity == VerifiedIdentity("alice", email_verified=True)
        verify.assert_called_once_with("token", app=application.return_value, check_revoked=True)


def test_unconfigured_auth_fails_closed():
    verifier = FirebaseIdentityVerifier(Settings(_env_file=None))
    with pytest.raises(IdentityUnavailable):
        verifier.verify("anything")


@pytest.mark.parametrize(
    "error_type",
    [
        auth.InvalidIdTokenError,
        auth.ExpiredIdTokenError,
        auth.RevokedIdTokenError,
        auth.UserDisabledError,
        auth.UserNotFoundError,
    ],
)
def test_firebase_rejected_sessions_are_unauthorized(error_type):
    verifier = FirebaseIdentityVerifier(Settings(_env_file=None, firebase_project_id="example"))
    provider_error = (
        error_type("private-provider-detail", None)
        if error_type is auth.ExpiredIdTokenError
        else error_type("private-provider-detail")
    )
    with (
        patch("app.services.identity.firebase_app", return_value=Mock()),
        patch(
            "app.services.identity.auth.verify_id_token",
            side_effect=provider_error,
        ),
        pytest.raises(InvalidIdentity),
    ):
        verifier.verify("invalid-session")


def test_bootstrap_rejects_unverified_accounts(accounts):
    client, engine, verifier = accounts
    verifier.verify.side_effect = lambda _: VerifiedIdentity("unverified")
    client.get("/api/v1/me", headers=headers())
    with Session(engine) as db:
        with pytest.raises(ValueError, match="email-verified"):
            bootstrap_superadmin(db, "unverified")
        assert db.scalar(select(User.role)) == "user"
        assert db.scalar(select(func.count()).select_from(AdminAuditLog)) == 0
