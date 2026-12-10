import base64
import binascii
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from threading import Lock
from typing import Annotated, Protocol

import firebase_admin
from fastapi import Depends
from firebase_admin import auth, credentials, exceptions

from app.core.config import Settings, get_settings


class InvalidIdentity(Exception):
    pass


class IdentityUnavailable(Exception):
    pass


@dataclass(frozen=True)
class VerifiedIdentity:
    uid: str
    email: str | None = None
    email_verified: bool = False
    display_name: str = ""


class IdentityVerifier(Protocol):
    def verify(self, token: str) -> VerifiedIdentity: ...


_initialization_lock = Lock()


def parse_service_account(raw: str) -> dict[str, str]:
    # Coolify and similar UIs can mangle a raw multiline JSON env value, so a
    # base64-encoded one (e.g. `base64 -w0`) is accepted as a fallback.
    try:
        return dict(json.loads(raw))
    except ValueError:
        pass
    try:
        decoded = base64.b64decode(raw, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError) as error:
        raise ValueError(
            "FIREBASE_SERVICE_ACCOUNT_JSON is neither valid JSON nor base64-encoded JSON."
        ) from error
    return dict(json.loads(decoded))


@lru_cache
def firebase_app(project_id: str, service_account: str) -> firebase_admin.App:
    if not project_id or os.getenv("FIREBASE_AUTH_EMULATOR_HOST"):
        # Emulator tokens must never be accepted accidentally by a deployed API.
        raise IdentityUnavailable
    try:
        credential = (
            credentials.Certificate(parse_service_account(service_account))
            if service_account
            else credentials.ApplicationDefault()
        )
        with _initialization_lock:
            name = "prayerpath-" + project_id
            try:
                return firebase_admin.get_app(name)
            except ValueError:
                return firebase_admin.initialize_app(
                    credential, {"projectId": project_id, "httpTimeout": 5}, name=name
                )
    except (ValueError, OSError) as error:
        raise IdentityUnavailable from error


class FirebaseIdentityVerifier:
    def __init__(self, settings: Settings):
        self.settings = settings

    def verify(self, token: str) -> VerifiedIdentity:
        try:
            application = firebase_app(
                self.settings.firebase_project_id,
                self.settings.firebase_service_account_json.get_secret_value(),
            )
            claims = auth.verify_id_token(token, app=application, check_revoked=True)
        except (auth.CertificateFetchError, exceptions.UnavailableError) as error:
            raise IdentityUnavailable from error
        except (
            auth.InvalidIdTokenError,
            auth.RevokedIdTokenError,
            auth.UserDisabledError,
            auth.UserNotFoundError,
            ValueError,
        ) as error:
            raise InvalidIdentity from error
        except Exception as error:
            # Credential/network failures must fail closed without returning provider secrets.
            raise IdentityUnavailable from error
        uid = claims.get("uid")
        if not isinstance(uid, str) or not uid or len(uid) > 128:
            raise InvalidIdentity
        email = claims.get("email")
        name = claims.get("name")
        return VerifiedIdentity(
            uid=uid,
            email=email[:320] if isinstance(email, str) else None,
            email_verified=claims.get("email_verified") is True,
            display_name=name[:100] if isinstance(name, str) else "",
        )


def get_identity_verifier(
    settings: Annotated[Settings, Depends(get_settings)],
) -> IdentityVerifier:
    return FirebaseIdentityVerifier(settings)
