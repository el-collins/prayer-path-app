import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Base, PrayerCategory, User


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_INTEGRATION_TESTS") != "1", reason="Requires live PostgreSQL")
def test_postgres_migration_matches_models_and_provisions_users():
    engine = create_engine(Settings().database_url.get_secret_value())
    # All DDL and test records live in a unique schema inside a rolled-back transaction.
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            schema = "prayerpath_test_" + uuid.uuid4().hex
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            command.upgrade(config, "head")
            context = MigrationContext.configure(connection)
            assert compare_metadata(context, Base.metadata) == []
            with Session(connection, join_transaction_mode="create_savepoint") as db:
                assert db.scalar(select(func.count()).select_from(PrayerCategory)) == 10
                db.add(User(firebase_uid="postgres-test", display_name="Test"))
                db.commit()
                assert db.scalar(select(User.role)) == "user"
            command.downgrade(config, "base")
        finally:
            transaction.rollback()
    engine.dispose()
