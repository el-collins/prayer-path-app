import uuid

from app.core.config import get_settings
from app.db import get_engine
from app.services.extraction.jobs import run_job
from app.services.programmes import run_batch, run_export
from app.workers.celery_app import celery_app


def ping() -> str:
    """Infrastructure smoke task. No product or user data is processed."""
    return "pong"


# Keep the callable typed; Celery's dynamically generated task has no type stubs.
celery_app.task(name="prayerpath.ping")(ping)


def process_document(job_id: str, run_token: str) -> None:
    settings = get_settings()
    run_job(
        get_engine(settings.database_url.get_secret_value()),
        settings,
        uuid.UUID(job_id),
        uuid.UUID(run_token),
    )


celery_app.task(
    name="prayerpath.process_document",
    soft_time_limit=7000,
    time_limit=7200,
    acks_late=True,
    reject_on_worker_lost=True,
)(process_document)


def process_programme_batch(batch_id: str, run_token: str) -> None:
    settings = get_settings()
    run_batch(
        get_engine(settings.database_url.get_secret_value()),
        settings,
        uuid.UUID(batch_id),
        uuid.UUID(run_token),
    )


celery_app.task(
    name="prayerpath.process_programme_batch",
    soft_time_limit=1800,
    time_limit=2000,
    acks_late=True,
    reject_on_worker_lost=True,
)(process_programme_batch)


def process_programme_export(export_id: str, run_token: str) -> None:
    settings = get_settings()
    run_export(
        get_engine(settings.database_url.get_secret_value()),
        settings,
        uuid.UUID(export_id),
        uuid.UUID(run_token),
    )


celery_app.task(
    name="prayerpath.process_programme_export",
    soft_time_limit=300,
    time_limit=360,
    acks_late=True,
    reject_on_worker_lost=True,
)(process_programme_export)
