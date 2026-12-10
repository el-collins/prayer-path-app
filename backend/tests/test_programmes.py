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
from app.api.v1.programmes import get_batch_dispatcher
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
from app.services.programmes import run_batch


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


def materialize_first_batch(engine, dispatcher):
    batch_id, token = map(uuid.UUID, dispatcher.call_args.args)
    dispatcher.reset_mock()
    run_batch(engine, batch_id, token)
    return batch_id, token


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
        {"generation_mode": "ai_assisted"},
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
        run_batch(engine, batch_id, token)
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

    def flaky(db, day):
        if day.id == day_two_id and calls["count"] == 0:
            calls["count"] += 1
            raise RuntimeError("simulated crash")
        return original(db, day)

    programmes_module.materialize_day = flaky
    try:
        run_batch(engine, batch_id, token)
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
    run_batch(engine, batch_id2, token2)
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
    run_batch(engine, batch_id, token)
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
