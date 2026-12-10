import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_accounts import accounts as library_accounts  # noqa: F401
from test_accounts import headers

import app.services.programmes as programmes_module
from app.api.v1.programmes import get_batch_dispatcher, get_export_dispatcher
from app.core.config import Settings, get_settings
from app.models import (
    DocumentPage,
    PrayerGuide,
    Programme,
    ProgrammeBatch,
    ProgrammeDay,
    ProgrammePlanPrayer,
    ProgrammePrayer,
    SourceDocument,
    SourcePrayerPoint,
)
from app.services.extraction.jobs import source_hash
from app.services.generation.generator import GeneratedPoint, Generation, validate_generation
from app.services.programmes import run_batch, run_export
from app.services.storage import get_document_storage

settings = Settings(_env_file=None)


@pytest.fixture
def library(library_accounts):  # noqa: F811
    client, engine, _ = library_accounts
    dispatcher = Mock()
    client.app.dependency_overrides[get_batch_dispatcher] = lambda: dispatcher
    user_id = uuid.UUID(client.get("/api/v1/me", headers=headers()).json()["id"])
    with Session(engine) as db:
        guide_ids = []
        for group in range(2):
            guide = PrayerGuide(title=f"Guide {group}", status="published", created_by=user_id)
            db.add(guide)
            db.flush()
            guide_ids.append(str(guide.id))
            document = SourceDocument(
                guide_id=guide.id,
                title=f"Document {group}",
                original_filename="test.pdf",
                file_size=100,
                r2_object_key=f"test/{group}",
                uploaded_by=user_id,
                processing_status="uploaded",
            )
            db.add(document)
            db.flush()
            page = DocumentPage(
                document_id=document.id,
                page_number=group + 1,
                text="Source",
                ocr_used=False,
                needs_review=False,
            )
            db.add(page)
            db.flush()
            for n in range(6):
                text = f"Prayer {group}-{n}. Preserve this wording."
                db.add(
                    SourcePrayerPoint(
                        page_id=page.id,
                        original_source_text=text,
                        approved_display_text=text,
                        source_hash=source_hash(text),
                        scripture_references=["Acts 2:47"],
                        review_status="approved",
                        extraction_metadata={},
                    )
                )
        db.commit()
    body = {
        "request_id": "request_original_123456",
        "name": "My programme",
        "total_days": 2,
        "prayers_per_day": 3,
        "guide_ids": guide_ids,
        "distribution_strategy": "balanced",
        "generation_mode": "original",
    }
    return client, engine, body, dispatcher


def create(client, body):
    response = client.post("/api/v1/programmes", headers=headers(), json=body)
    assert response.status_code == 201, response.text
    return response.json()


class StubGenerator:
    """Deterministic stand-in for a provider adapter; never makes a network call."""

    provider = "stub"
    model = "stub-model"

    def __init__(self, scripture_references=None):
        self.scripture_references = scripture_references
        self.last_usage = {"eval_count": 7}

    def generate(self, contexts, topic):
        # Real adapters validate before returning (see generator.py); mirror that here
        # so a test exercising the full pipeline still catches a validation failure.
        return validate_generation(
            Generation(
                items=[
                    GeneratedPoint(
                        text=f"AI-written: {context.text} ({topic or 'no topic'})",
                        scripture_references=(
                            self.scripture_references
                            if self.scripture_references is not None
                            else []
                        ),
                    )
                    for context in contexts
                ]
            ),
            contexts,
        )


def materialize_first_batch(engine, dispatcher):
    batch_id, token = map(uuid.UUID, dispatcher.call_args.args)
    dispatcher.reset_mock()
    run_batch(engine, settings, batch_id, token)
    return batch_id, token


def run_queued_export(engine, storage, dispatcher):
    export_id, token = map(uuid.UUID, dispatcher.call_args.args)
    dispatcher.reset_mock()
    run_export(engine, settings, export_id, token, storage=storage)
    return export_id, token


def test_plan_is_complete_unique_balanced_and_reads_do_not_mutate(library):
    client, engine, body, dispatcher = library
    programme = create(client, body)
    materialize_first_batch(engine, dispatcher)
    path = f"/api/v1/programmes/{programme['id']}"
    overview = client.get(path, headers=headers()).json()
    assert overview["completed_days"] == 0
    assert overview["ready_days"] == 2
    assert overview["pending_days"] == overview["failed_days"] == 0
    assert overview["active_batch"] is None
    assert overview["can_queue_next"] is False
    assert len(overview["days"]) == 2
    assert all(
        day["generation_status"] == "ready" and day["completed_at"] is None
        for day in overview["days"]
    )
    prayers = []
    for n in (1, 2):
        response = client.get(f"{path}/days/{n}", headers=headers())
        assert response.headers["cache-control"] == "no-store"
        assert response.json() == client.get(f"{path}/days/{n}", headers=headers()).json()
        prayers.extend(response.json()["prayers"])
    assert len({p["source_point_id"] for p in prayers}) == 6
    assert Counter(p["source_guide_title"] for p in prayers) == {"Guide 0": 3, "Guide 1": 3}
    assert client.get(path, headers=headers()).json()["completed_days"] == 0
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ProgrammeDay)) == 2
        assert db.scalar(select(func.count()).select_from(ProgrammePrayer)) == 6
        assert db.scalar(select(func.count()).select_from(ProgrammePlanPrayer)) == 6
        assert db.scalar(select(ProgrammeBatch).where(ProgrammeBatch.status == "completed"))


def test_snapshots_survive_source_edits_and_unpublication(library):
    client, engine, body, dispatcher = library
    item = create(client, body)
    materialize_first_batch(engine, dispatcher)
    path = f"/api/v1/programmes/{item['id']}/days/1"
    before = client.get(path, headers=headers()).json()
    with Session(engine) as db:
        for point in db.scalars(select(SourcePrayerPoint)):
            point.approved_display_text = "Changed source"
            point.scripture_references = []
            point.review_status = "rejected"
        for guide in db.scalars(select(PrayerGuide)):
            guide.title = "Changed guide"
            guide.status = "draft"
        db.commit()
    assert client.get(path, headers=headers()).json() == before


def test_ownership_completion_and_idempotent_create(library):
    client, engine, body, dispatcher = library
    item = create(client, body)
    materialize_first_batch(engine, dispatcher)
    assert create(client, body)["id"] == item["id"]
    dispatcher.assert_not_called()
    assert (
        client.post(
            "/api/v1/programmes", headers=headers(), json={**body, "name": "Different"}
        ).status_code
        == 409
    )
    path = f"/api/v1/programmes/{item['id']}"
    for suffix in ["", "/days/1", "/batches"]:
        assert client.get(path + suffix, headers=headers("bob")).status_code == 404
        assert client.get(path + suffix).status_code == 401
    assert client.post(path + "/batches/next", headers=headers("bob")).status_code == 404
    endpoint = path + "/days/1/completion"
    assert client.put(endpoint, headers=headers("bob"), json={"completed": True}).status_code == 404
    first = client.put(endpoint, headers=headers(), json={"completed": True}).json()
    assert first["completed_at"]
    assert (
        client.put(endpoint, headers=headers(), json={"completed": True}).json()["completed_at"]
        == first["completed_at"]
    )
    assert client.get(path, headers=headers()).json()["completed_days"] == 1
    assert (
        client.put(endpoint, headers=headers(), json={"completed": False}).json()["completed_at"]
        is None
    )
    assert client.get("/api/v1/programmes", headers=headers("bob")).json() == []
    assert client.get("/api/v1/programmes?offset=1", headers=headers()).json() == []
    assert client.get(path + "/days/999", headers=headers()).status_code == 404
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Programme)) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"total_days": 0},
        {"total_days": 31},
        {"prayers_per_day": 11},
        {"generation_mode": "bogus"},
        {"generation_mode": "original", "topic": "Healing"},
        {"name": " "},
        {"user_id": str(uuid.uuid4())},
        {"guide_ids": []},
    ],
)
def test_invalid_programme_input(library, change):
    client, _, body, _ = library
    assert (
        client.post("/api/v1/programmes", headers=headers(), json={**body, **change}).status_code
        == 422
    )


def test_shortage_duplicate_text_and_unpublished_guides(library):
    client, engine, body, _ = library
    with Session(engine) as db:
        for point in db.scalars(select(SourcePrayerPoint)):
            point.approved_display_text = "Same text across editions"
        db.commit()
    response = client.post("/api/v1/programmes", headers=headers(), json=body)
    assert response.status_code == 422
    assert "have 1" in response.json()["detail"]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Programme)) == 0
        guide = db.get(PrayerGuide, uuid.UUID(body["guide_ids"][0]))
        guide.status = "draft"
        db.commit()
    assert client.post("/api/v1/programmes", headers=headers(), json=body).status_code == 422


@pytest.mark.parametrize("strategy", ["random", "balanced"])
def test_only_approved_points_are_selected_from_uneven_guides(library, strategy):
    client, engine, body, dispatcher = library
    with Session(engine) as db:
        points = list(db.scalars(select(SourcePrayerPoint).order_by(SourcePrayerPoint.id)))
        # Leave only one eligible prayer in the first guide.
        first_page = points[0].page_id
        excluded = [p for p in points if p.page_id == first_page][1:]
        for index, point in enumerate(excluded):
            point.review_status = "draft" if index % 2 else "rejected"
        excluded_ids = {str(p.id) for p in excluded}
        db.commit()
    item = create(client, {**body, "distribution_strategy": strategy})
    materialize_first_batch(engine, dispatcher)
    prayers = []
    for day in (1, 2):
        prayers.extend(
            client.get(f"/api/v1/programmes/{item['id']}/days/{day}", headers=headers()).json()[
                "prayers"
            ]
        )
    assert len(prayers) == 6
    assert not excluded_ids.intersection(p["source_point_id"] for p in prayers)
    assert len({p["source_point_id"] for p in prayers}) == 6
    if strategy == "balanced":
        assert sorted(Counter(p["source_guide_title"] for p in prayers).values()) == [1, 5]


def test_new_programme_starts_queued_until_first_batch_runs(library):
    client, engine, body, dispatcher = library
    programme = create(client, body)
    dispatcher.assert_called_once()
    path = f"/api/v1/programmes/{programme['id']}"
    overview = client.get(path, headers=headers()).json()
    assert overview["queued_days"] == 2
    assert overview["ready_days"] == 0
    assert overview["active_batch"]["status"] == "queued"
    assert overview["can_queue_next"] is False
    assert client.get(f"{path}/days/1", headers=headers()).json()["day"]["generation_status"] == (
        "queued"
    )
    completion_attempt = client.put(
        f"{path}/days/1/completion", headers=headers(), json={"completed": True}
    )
    assert completion_attempt.status_code == 409


def test_queue_delivery_failure_keeps_plan_and_retry_recovers(library):
    client, engine, body, dispatcher = library
    dispatcher.side_effect = RuntimeError("broker private error")
    programme = create(client, body)
    path = f"/api/v1/programmes/{programme['id']}"
    overview = client.get(path, headers=headers()).json()
    assert overview["failed_days"] == 2
    assert overview["active_batch"]["status"] == "failed"
    assert "private error" not in str(overview)
    batch_id = overview["active_batch"]["id"]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ProgrammePlanPrayer)) == 6
    dispatcher.side_effect = None
    response = client.post(f"{path}/batches/{batch_id}/retry", headers=headers())
    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    materialize_first_batch(engine, dispatcher)
    overview = client.get(path, headers=headers()).json()
    assert overview["ready_days"] == 2


def test_duplicate_batch_delivery_does_not_duplicate_prayers(library):
    client, engine, body, dispatcher = library
    create(client, body)
    batch_id, token = map(uuid.UUID, dispatcher.call_args.args)
    for _ in range(2):
        run_batch(engine, settings, batch_id, token)
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ProgrammePrayer)) == 6
        assert db.get(ProgrammeBatch, batch_id).status == "completed"


def test_partial_failure_keeps_successful_day_and_retry_resumes(library):
    client, engine, body, dispatcher = library
    programme = create(client, body)
    batch_id, token = map(uuid.UUID, dispatcher.call_args.args)
    with Session(engine) as db:
        programme_id = uuid.UUID(programme["id"])
        day_two = db.scalar(
            select(ProgrammeDay).where(
                ProgrammeDay.programme_id == programme_id, ProgrammeDay.day_number == 2
            )
        )
        day_two_id = day_two.id
    original = programmes_module.materialize_day
    calls = {"count": 0}

    def flaky(db, day, *args):
        if day.id == day_two_id and calls["count"] == 0:
            calls["count"] += 1
            raise RuntimeError("simulated crash")
        return original(db, day, *args)

    programmes_module.materialize_day = flaky
    try:
        run_batch(engine, settings, batch_id, token)
    finally:
        programmes_module.materialize_day = original
    path = f"/api/v1/programmes/{programme['id']}"
    overview = client.get(path, headers=headers()).json()
    statuses = {day["day_number"]: day["generation_status"] for day in overview["days"]}
    assert statuses[1] == "ready"
    assert statuses[2] == "failed"
    assert overview["active_batch"]["status"] == "failed"
    retry = client.post(f"{path}/batches/{batch_id}/retry", headers=headers())
    assert retry.status_code == 200
    batch_id2, token2 = map(uuid.UUID, dispatcher.call_args.args)
    assert batch_id2 == batch_id
    run_batch(engine, settings, batch_id2, token2)
    overview = client.get(path, headers=headers()).json()
    assert overview["ready_days"] == 2
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ProgrammePrayer)) == 6


def test_stale_lease_allows_retry_of_crashed_worker(library):
    client, engine, body, dispatcher = library
    programme = create(client, body)
    batch_id, _ = map(uuid.UUID, dispatcher.call_args.args)
    with Session(engine) as db:
        batch = db.get(ProgrammeBatch, batch_id)
        batch.status = "running"
        batch.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    path = f"/api/v1/programmes/{programme['id']}"
    response = client.post(f"{path}/batches/{batch_id}/retry", headers=headers())
    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    with Session(engine) as db:
        assert db.get(ProgrammeBatch, batch_id).run_token is not None
    materialize_first_batch(engine, dispatcher)
    assert client.get(path, headers=headers()).json()["ready_days"] == 2


def test_active_lease_rejects_concurrent_retry_and_next_batch(library):
    client, engine, body, dispatcher = library
    programme = create(client, body)
    batch_id, token = map(uuid.UUID, dispatcher.call_args.args)
    dispatcher.reset_mock()
    path = f"/api/v1/programmes/{programme['id']}"
    # The batch is still actively leased (queued); retry is a no-op, not a second dispatch.
    retry = client.post(f"{path}/batches/{batch_id}/retry", headers=headers())
    assert retry.status_code == 200
    dispatcher.assert_not_called()
    next_response = client.post(f"{path}/batches/next", headers=headers())
    assert next_response.status_code == 202
    dispatcher.assert_not_called()
    run_batch(engine, settings, batch_id, token)
    assert client.post(f"{path}/batches/next", headers=headers()).status_code == 409


def test_next_batch_covers_remaining_days_when_batch_size_is_smaller(library):
    client, engine, body, dispatcher = library
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, programme_batch_size=1
    )
    programme = create(client, {**body, "total_days": 2, "prayers_per_day": 3})
    path = f"/api/v1/programmes/{programme['id']}"
    materialize_first_batch(engine, dispatcher)
    overview = client.get(path, headers=headers()).json()
    assert overview["ready_days"] == 1
    assert overview["pending_days"] == 1
    assert overview["can_queue_next"] is True
    next_response = client.post(f"{path}/batches/next", headers=headers())
    assert next_response.status_code == 202
    materialize_first_batch(engine, dispatcher)
    overview = client.get(path, headers=headers()).json()
    assert overview["ready_days"] == 2
    assert overview["can_queue_next"] is False
    assert client.post(f"{path}/batches/next", headers=headers()).status_code == 409
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ProgrammeBatch)) == 2


def test_ai_assisted_batch_generates_labeled_ai_content(library, monkeypatch):
    client, engine, body, dispatcher = library
    monkeypatch.setattr(programmes_module, "get_generator", lambda settings: StubGenerator())
    programme = create(
        client, {**body, "generation_mode": "ai_assisted", "topic": "Healing"}
    )
    materialize_first_batch(engine, dispatcher)
    prayers = []
    for n in (1, 2):
        prayers.extend(
            client.get(f"/api/v1/programmes/{programme['id']}/days/{n}", headers=headers()).json()[
                "prayers"
            ]
        )
    assert len(prayers) == 6
    assert all(p["content_type"] == "ai_generated" for p in prayers)
    assert all(p["source_point_id"] is None for p in prayers)
    assert all(p["context_source_point_id"] is not None for p in prayers)
    assert all(p["ai_provider"] == "stub" and p["ai_model"] == "stub-model" for p in prayers)
    assert all(p["prompt_version"] for p in prayers)
    assert all(p["text_snapshot"].startswith("AI-written:") for p in prayers)
    assert all("Healing" in p["text_snapshot"] for p in prayers)
    with Session(engine) as db:
        batch = db.scalar(select(ProgrammeBatch).where(ProgrammeBatch.status == "completed"))
        assert batch.ai_usage == {"eval_count": 14}


def test_hybrid_batch_mixes_original_and_ai_generated(library, monkeypatch):
    client, engine, body, dispatcher = library
    monkeypatch.setattr(programmes_module, "get_generator", lambda settings: StubGenerator())
    programme = create(client, {**body, "generation_mode": "hybrid"})
    materialize_first_batch(engine, dispatcher)
    prayers = []
    for n in (1, 2):
        prayers.extend(
            client.get(f"/api/v1/programmes/{programme['id']}/days/{n}", headers=headers()).json()[
                "prayers"
            ]
        )
    assert Counter(p["content_type"] for p in prayers) == {"original": 3, "ai_generated": 3}
    for p in prayers:
        if p["content_type"] == "original":
            assert p["source_point_id"] is not None
            assert p["context_source_point_id"] is None
        else:
            assert p["source_point_id"] is None
            assert p["context_source_point_id"] is not None


def test_ai_generation_batch_fails_cleanly_when_not_configured(library):
    client, engine, body, dispatcher = library
    programme = create(client, {**body, "generation_mode": "ai_assisted"})
    batch_id, token = map(uuid.UUID, dispatcher.call_args.args)
    run_batch(engine, settings, batch_id, token)
    overview = client.get(f"/api/v1/programmes/{programme['id']}", headers=headers()).json()
    assert overview["active_batch"]["status"] == "failed"
    assert "not configured" not in str(overview)


def test_full_export_completes_and_is_reused_for_the_same_content_version(library):
    client, engine, body, dispatcher = library
    export_dispatcher = Mock()
    client.app.dependency_overrides[get_export_dispatcher] = lambda: export_dispatcher
    storage = Mock()
    programme = create(client, body)
    materialize_first_batch(engine, dispatcher)
    path = f"/api/v1/programmes/{programme['id']}/exports"
    first = client.post(path, headers=headers(), json={"format": "pdf", "scope": "full"})
    assert first.status_code == 202
    export_dispatcher.assert_called_once()
    run_queued_export(engine, storage, export_dispatcher)
    storage.upload_bytes.assert_called_once()
    key, data, content_type = storage.upload_bytes.call_args.args
    assert key.endswith(f"{first.json()['id']}.pdf")
    assert data.startswith(b"%PDF")
    assert content_type == "application/pdf"
    completed = client.get(path, headers=headers()).json()
    assert completed[0]["status"] == "completed"
    assert completed[0]["file_size"] > 0

    second = client.post(path, headers=headers(), json={"format": "pdf", "scope": "full"})
    assert second.status_code == 202
    assert second.json()["id"] == first.json()["id"]
    export_dispatcher.assert_not_called()


def test_docx_export_renders_and_downloads_with_presigned_url(library):
    client, engine, body, dispatcher = library
    export_dispatcher = Mock()
    client.app.dependency_overrides[get_export_dispatcher] = lambda: export_dispatcher
    storage = Mock()
    storage.download_url.return_value = "https://storage.example/export.docx"
    client.app.dependency_overrides[get_document_storage] = lambda: storage
    programme = create(client, body)
    materialize_first_batch(engine, dispatcher)
    path = f"/api/v1/programmes/{programme['id']}/exports"
    created = client.post(path, headers=headers(), json={"format": "docx", "scope": "full"})
    export_id = created.json()["id"]
    run_queued_export(engine, storage, export_dispatcher)
    download = client.get(f"{path}/{export_id}", headers=headers())
    assert download.status_code == 200
    body_json = download.json()
    assert body_json["export"]["status"] == "completed"
    assert body_json["download_url"] == "https://storage.example/export.docx"
    assert body_json["note"] is None


def test_selected_days_export_rejects_a_day_outside_the_programme(library):
    client, engine, body, dispatcher = library
    programme = create(client, body)
    materialize_first_batch(engine, dispatcher)
    path = f"/api/v1/programmes/{programme['id']}/exports"
    response = client.post(
        path,
        headers=headers(),
        json={"format": "pdf", "scope": "selected_days", "selected_days": [5]},
    )
    assert response.status_code == 422


def test_export_of_partially_ready_programme_notes_the_gap_and_downloads(library):
    client, engine, body, dispatcher = library
    export_dispatcher = Mock()
    client.app.dependency_overrides[get_export_dispatcher] = lambda: export_dispatcher
    storage = Mock()
    storage.download_url.return_value = "https://storage.example/partial.pdf"
    client.app.dependency_overrides[get_document_storage] = lambda: storage
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, programme_batch_size=1
    )
    programme = create(client, {**body, "total_days": 2, "prayers_per_day": 3})
    materialize_first_batch(engine, dispatcher)  # only day 1 is ready
    path = f"/api/v1/programmes/{programme['id']}/exports"
    created = client.post(path, headers=headers(), json={"format": "pdf", "scope": "full"})
    export_id = created.json()["id"]
    run_queued_export(engine, storage, export_dispatcher)
    download = client.get(f"{path}/{export_id}", headers=headers()).json()
    assert download["export"]["status"] == "completed"
    assert "only the days that were ready" in download["note"]


def test_export_fails_cleanly_when_no_day_is_ready_yet(library):
    client, engine, body, dispatcher = library
    export_dispatcher = Mock()
    client.app.dependency_overrides[get_export_dispatcher] = lambda: export_dispatcher
    storage = Mock()
    programme = create(client, body)
    # No batch has been materialized: every day is still pending/queued.
    path = f"/api/v1/programmes/{programme['id']}/exports"
    client.post(path, headers=headers(), json={"format": "pdf", "scope": "full"})
    run_queued_export(engine, storage, export_dispatcher)
    status = client.get(path, headers=headers()).json()[0]
    assert status["status"] == "failed"
    assert "have been generated yet" in status["error_message"]
    storage.upload_bytes.assert_not_called()


def test_new_batch_invalidates_a_cached_export_of_a_different_content_version(library):
    client, engine, body, dispatcher = library
    export_dispatcher = Mock()
    client.app.dependency_overrides[get_export_dispatcher] = lambda: export_dispatcher
    storage = Mock()
    storage.download_url.return_value = "https://storage.example/full.pdf"
    client.app.dependency_overrides[get_document_storage] = lambda: storage
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, programme_batch_size=1
    )
    programme = create(client, {**body, "total_days": 2, "prayers_per_day": 3})
    materialize_first_batch(engine, dispatcher)  # day 1 ready, day 2 still pending
    path = f"/api/v1/programmes/{programme['id']}/exports"
    first = client.post(path, headers=headers(), json={"format": "pdf", "scope": "full"})
    run_queued_export(engine, storage, export_dispatcher)

    client.post(f"/api/v1/programmes/{programme['id']}/batches/next", headers=headers())
    materialize_first_batch(engine, dispatcher)  # day 2 now ready too; content_version bumped

    second = client.post(path, headers=headers(), json={"format": "pdf", "scope": "full"})
    assert second.json()["id"] != first.json()["id"]
    export_dispatcher.assert_called_once()
    run_queued_export(engine, storage, export_dispatcher)
    download = client.get(f"{path}/{second.json()['id']}", headers=headers()).json()
    assert download["note"] is None


def test_archive_hides_a_programme_from_the_default_list_and_delete_removes_its_rows(library):
    client, engine, body, dispatcher = library
    programme = create(client, body)
    materialize_first_batch(engine, dispatcher)
    archived = client.put(
        f"/api/v1/programmes/{programme['id']}/archive",
        headers=headers(),
        json={"archived": True},
    )
    assert archived.status_code == 200
    assert archived.json()["archived_at"] is not None
    listed = client.get("/api/v1/programmes", headers=headers()).json()
    assert programme["id"] not in [item["id"] for item in listed]
    listed_with_archived = client.get(
        "/api/v1/programmes", headers=headers(), params={"include_archived": True}
    ).json()
    assert programme["id"] in [item["id"] for item in listed_with_archived]

    deleted = client.delete(f"/api/v1/programmes/{programme['id']}", headers=headers())
    assert deleted.status_code == 204
    with Session(engine) as db:
        assert db.get(Programme, uuid.UUID(programme["id"])) is None
        assert (
            db.scalar(
                select(func.count())
                .select_from(ProgrammePrayer)
                .where(ProgrammePrayer.programme_id == uuid.UUID(programme["id"]))
            )
            == 0
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(SourcePrayerPoint)
                .where(SourcePrayerPoint.review_status == "approved")
            )
            > 0
        )


def test_generation_rejects_fabricated_scripture_and_fails_batch(library, monkeypatch):
    client, engine, body, dispatcher = library
    monkeypatch.setattr(
        programmes_module,
        "get_generator",
        lambda settings: StubGenerator(scripture_references=["Invented 1:1"]),
    )
    programme = create(client, {**body, "generation_mode": "ai_assisted"})
    batch_id, token = map(uuid.UUID, dispatcher.call_args.args)
    run_batch(engine, settings, batch_id, token)
    overview = client.get(f"/api/v1/programmes/{programme['id']}", headers=headers()).json()
    assert overview["active_batch"]["status"] == "failed"
