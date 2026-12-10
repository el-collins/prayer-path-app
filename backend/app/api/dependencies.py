from typing import Annotated

from fastapi import Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import Database
from app.models import User
from app.services.identity import (
    IdentityUnavailable,
    IdentityVerifier,
    InvalidIdentity,
    get_identity_verifier,
)

bearer = HTTPBearer(auto_error=False)


def current_user(
    response: Response,
    db: Database,
    verifier: Annotated[IdentityVerifier, Depends(get_identity_verifier)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    response.headers["Cache-Control"] = "no-store"
    unauthorized = HTTPException(
        401,
        "Sign in to continue.",
        headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
    )
    if credentials is None:
        raise unauthorized
    try:
        identity = verifier.verify(credentials.credentials)
    except InvalidIdentity:
        raise unauthorized from None
    except IdentityUnavailable:
        raise HTTPException(
            503, "Sign-in verification is unavailable. Please try again later."
        ) from None
    user = db.scalar(select(User).where(User.firebase_uid == identity.uid))
    if user is None:
        user = User(
            firebase_uid=identity.uid,
            email=identity.email,
            email_verified=identity.email_verified,
            display_name=identity.display_name,
        )
        try:
            with db.begin_nested():
                db.add(user)
                db.flush()
        except IntegrityError:
            # Concurrent first requests can provision the same UID. Reuse the winner.
            user = db.scalar(select(User).where(User.firebase_uid == identity.uid))
            if user is None:
                raise
    if not user.is_active:
        raise HTTPException(403, "This account is inactive.")
    # Identity-provider attributes are authoritative; display name and role are local.
    user.email = identity.email
    user.email_verified = identity.email_verified
    db.commit()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role not in {"admin", "superadmin"}:
        raise HTTPException(403, "Administrator access is required.")
    if not user.email_verified:
        raise HTTPException(403, "Verify your email before accessing administration.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
