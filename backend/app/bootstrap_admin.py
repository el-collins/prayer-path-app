"""Explicit local command to promote the first verified account; no public bootstrap endpoint."""

import argparse

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import get_engine
from app.models import AdminAuditLog, User


def bootstrap_superadmin(db: Session, firebase_uid: str) -> None:
    if db.get_bind().dialect.name == "postgresql":
        # Serializes simultaneous bootstrap attempts, including different UIDs.
        db.execute(text("SELECT pg_advisory_xact_lock(734821952)"))
    if db.scalar(select(User.id).where(User.role == "superadmin")) is not None:
        raise ValueError("A superadmin already exists. Bootstrap is disabled.")
    user = db.scalar(select(User).where(User.firebase_uid == firebase_uid).with_for_update())
    if user is None or not user.is_active or not user.email_verified:
        raise ValueError("Sign in with an active, email-verified account before bootstrapping.")
    db.add(
        AdminAuditLog(
            actor_id=None,
            action="bootstrap_superadmin",
            target_id=user.id,
            before_data={"role": user.role},
            after_data={"role": "superadmin"},
        )
    )
    user.role = "superadmin"
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--firebase-uid", required=True)
    args = parser.parse_args()
    with Session(get_engine(get_settings().database_url.get_secret_value())) as db:
        try:
            bootstrap_superadmin(db, args.firebase_uid)
        except ValueError as error:
            parser.exit(1, str(error) + chr(10))
    print("First superadmin created and audit entry recorded.")


if __name__ == "__main__":
    main()
