import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from app.models import PrayerCategory


def test_initial_migration_seeds_categories_and_downgrades():
    path = Path(__file__).resolve().parents[1] / "migrations/versions/0001_accounts_categories.py"
    spec = importlib.util.spec_from_file_location("initial_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
            with Session(connection) as db:
                categories = db.scalars(
                    select(PrayerCategory).order_by(PrayerCategory.sort_order)
                ).all()
                assert len(categories) == 10
                assert len({category.slug for category in categories}) == 10
                assert categories[0].name == "New converts"
            assert set(inspect(connection).get_table_names()) == {
                "users",
                "prayer_categories",
                "admin_audit_logs",
            }
            migration.downgrade()
            assert inspect(connection).get_table_names() == []
    engine.dispose()


def test_guide_migration_preserves_categories_and_reverses():
    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        assert "prayer_guides" in inspect(connection).get_table_names()
        assert "source_documents" in inspect(connection).get_table_names()
        with Session(connection) as db:
            assert len(db.scalars(select(PrayerCategory)).all()) == 10
        command.downgrade(config, "0001_accounts_categories")
        assert "prayer_guides" not in inspect(connection).get_table_names()
        assert "source_documents" not in inspect(connection).get_table_names()
        assert "prayer_categories" in inspect(connection).get_table_names()
    engine.dispose()


def test_all_migrations_match_model_metadata():
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.config import Config

    from app.models import Base

    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []
        command.downgrade(config, "base")
        assert inspect(connection).get_table_names() == ["alembic_version"]
    engine.dispose()
