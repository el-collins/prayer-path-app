import uuid

from sqlalchemy.orm import Session
from test_accounts import headers
from test_documents import admin, documents, library_accounts  # noqa: F401
from test_extraction import TEXT, processing  # noqa: F401

from app.models import DocumentPage


def test_review_publication_and_unpublication_visibility(processing):  # noqa: F811
    client, engine, _, payload, doc_id, _ = processing
    with Session(engine) as db:
        page = DocumentPage(
            document_id=uuid.UUID(doc_id),
            page_number=3,
            text=TEXT,
            ocr_used=True,
            needs_review=False,
        )
        db.add(page)
        db.commit()
        page_id = str(page.id)
    publication = f"/api/v1/admin/guides/{payload['guide_id']}/publication"
    member_path = f"/api/v1/guides/{payload['guide_id']}/points"
    assert client.post(publication, headers=headers(), json={"published": True}).status_code == 409
    response = client.post(
        f"/api/v1/admin/pages/{page_id}/points",
        headers=headers(),
        json={"original_source_text": TEXT},
    )
    assert response.status_code == 201
    point = response.json()
    assert (
        client.post(
            f"/api/v1/admin/pages/{page_id}/points",
            headers=headers(),
            json={"original_source_text": TEXT},
        ).status_code
        == 409
    )
    assert client.get(member_path, headers=headers("bob")).status_code == 404
    body = {
        "version": 1,
        "approved_display_text": "Reviewed prayer",
        "scripture_references": ["Acts 2:47"],
        "review_status": "approved",
    }
    review_path = f"/api/v1/admin/points/{point['id']}"
    assert client.put(review_path, headers=headers("bob"), json=body).status_code == 403
    reviewed = client.put(review_path, headers=headers(), json=body)
    assert reviewed.status_code == 200
    assert reviewed.json()["original_source_text"] == TEXT
    assert reviewed.json()["version"] == 2
    assert client.put(review_path, headers=headers(), json=body).status_code == 409
    admin_guide = client.get(
        f"/api/v1/admin/guides/{payload['guide_id']}", headers=headers()
    ).json()
    assert admin_guide["approved_point_count"] == 1
    assert admin_guide["total_point_count"] == 1
    assert client.post(publication, headers=headers(), json={"published": True}).status_code == 200
    prayers = client.get(member_path, headers=headers("bob")).json()
    assert prayers[0]["text"] == "Reviewed prayer"
    assert prayers[0]["source_page"] == 3
    assert "extraction_metadata" not in prayers[0]
    assert (
        client.get("/api/v1/guides", headers=headers("bob")).json()[0]["approved_point_count"] == 1
    )
    assert (
        client.put(
            review_path, headers=headers(), json={**body, "version": 2, "review_status": "rejected"}
        ).status_code
        == 200
    )
    assert client.get(member_path, headers=headers("bob")).json() == []
    assert client.get("/api/v1/guides", headers=headers("bob")).json() == []
    assert client.post(publication, headers=headers(), json={"published": False}).status_code == 200
    assert client.get(member_path, headers=headers("bob")).status_code == 404


def test_processing_review_reject_members_and_identification_requires_setup(processing):  # noqa: F811
    client, _, _, payload, doc_id, dispatcher = processing
    prefix = f"/api/v1/admin/documents/{doc_id}"
    for suffix in ["/jobs", "/pages"]:
        assert client.get(prefix + suffix, headers=headers("bob")).status_code == 403
        assert client.get(prefix + suffix).status_code == 401
    assert client.post(prefix + "/process/extract", headers=headers("bob")).status_code == 403
    assert client.post(prefix + "/process/identify", headers=headers()).status_code == 409
    dispatcher.assert_not_called()
    assert (
        client.post(
            f"/api/v1/admin/guides/{payload['guide_id']}/publication",
            headers=headers("bob"),
            json={"published": True},
        ).status_code
        == 403
    )
