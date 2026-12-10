import io
import uuid
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_accounts import headers
from test_library import admin, library_accounts  # noqa: F401

from app.core.config import Settings
from app.models import AdminAuditLog, SourceDocument, User
from app.services.storage import InvalidUpload, R2Storage, StorageUnavailable, get_document_storage


@pytest.fixture
def documents(admin):  # noqa: F811
    client, engine = admin
    storage = Mock()
    storage.upload_url.return_value = "https://storage.example/upload"
    storage.download_url.return_value = "https://storage.example/download"
    client.app.dependency_overrides[get_document_storage] = lambda: storage
    guide = client.post("/api/v1/admin/guides", headers=headers(), json={"title": "Prayer"}).json()
    payload = {
        "guide_id": guide["id"],
        "title": "Original",
        "original_filename": "guide.pdf",
        "file_size": 100,
    }
    return client, engine, storage, payload


def start(client, payload):
    response = client.post("/api/v1/admin/documents/upload-url", headers=headers(), json=payload)
    assert response.status_code == 201
    return response.json()["document"]


def test_document_lifecycle_is_private_and_idempotent(documents):
    client, engine, storage, payload = documents
    document = start(client, payload)
    path = f"/api/v1/admin/documents/{document['id']}"
    assert "r2_object_key" not in document
    assert client.post(path + "/download-url", headers=headers()).status_code == 409
    assert client.post(path + "/upload-url", headers=headers()).status_code == 200
    for _ in range(2):
        response = client.post(path + "/complete-upload", headers=headers())
        assert response.status_code == 200
        assert response.json()["processing_status"] == "uploaded"
        assert response.headers["cache-control"] == "no-store"
    storage.promote_pdf.assert_called_once_with(
        f"staging/{document['id']}.pdf", f"originals/{document['id']}.pdf", 100
    )
    assert client.post(path + "/upload-url", headers=headers()).status_code == 409
    assert client.post(path + "/download-url", headers=headers()).json()["expires_in"] == 60
    assert client.get(path, headers=headers()).json()["id"] == document["id"]
    assert (
        len(
            client.get(
                "/api/v1/admin/documents",
                headers=headers(),
                params={"guide_id": payload["guide_id"]},
            ).json()
        )
        == 1
    )
    assert client.get("/api/v1/admin/documents?offset=1", headers=headers()).json() == []
    with Session(engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(AdminAuditLog)
                .where(AdminAuditLog.action == "document.uploaded")
            )
            == 1
        )


def test_failed_verification_keeps_pending_record(documents):
    client, engine, storage, payload = documents
    item = start(client, payload)
    path = f"/api/v1/admin/documents/{item['id']}/complete-upload"
    storage.promote_pdf.side_effect = InvalidUpload("Not a PDF.")
    assert client.post(path, headers=headers()).status_code == 422
    storage.promote_pdf.side_effect = StorageUnavailable
    assert client.post(path, headers=headers()).status_code == 503
    with Session(engine) as db:
        assert db.get(SourceDocument, uuid.UUID(item["id"])).processing_status == "pending_upload"
    storage.promote_pdf.side_effect = None
    assert client.post(path, headers=headers()).status_code == 200


@pytest.mark.parametrize(
    "change,status",
    [
        ({"file_size": 0}, 422),
        ({"file_size": 51 * 1024 * 1024}, 413),
        ({"original_filename": "../a.pdf"}, 422),
        ({"original_filename": "a.txt"}, 422),
        ({"guide_id": str(uuid.uuid4())}, 404),
        ({"r2_object_key": "other"}, 422),
    ],
)
def test_invalid_upload_requests(documents, change, status):
    client, _, storage, payload = documents
    assert (
        client.post(
            "/api/v1/admin/documents/upload-url", headers=headers(), json={**payload, **change}
        ).status_code
        == status
    )
    storage.upload_url.assert_not_called()


def test_document_operations_recheck_role(documents):
    client, engine, storage, payload = documents
    item = start(client, payload)
    storage.reset_mock()
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.firebase_uid == "alice"))
        user.role = "user"
        db.commit()
    path = f"/api/v1/admin/documents/{item['id']}"
    for suffix in ["/upload-url", "/complete-upload", "/download-url"]:
        assert client.post(path + suffix, headers=headers()).status_code == 403
        assert client.post(path + suffix).status_code == 401
    assert client.get(path, headers=headers()).status_code == 403
    assert client.get("/api/v1/admin/documents", headers=headers()).status_code == 403
    assert (
        client.post(
            "/api/v1/admin/documents/upload-url", headers=headers(), json=payload
        ).status_code
        == 403
    )
    assert not storage.mock_calls


def test_storage_checks_header_size_and_conditional_copy():
    client = Mock()
    client.head_object.return_value = {
        "ContentLength": 10,
        "ContentType": "application/pdf",
        "ETag": '"version1"',
    }
    client.get_object.return_value = {"Body": io.BytesIO(b"%PDF-1.7")}
    storage = R2Storage(client, "private")
    storage.promote_pdf("staging/doc", "originals/doc", 10)
    assert client.get_object.call_args.kwargs["IfMatch"] == '"version1"'
    assert client.copy_object.call_args.kwargs["CopySourceIfMatch"] == '"version1"'
    assert client.copy_object.call_args.kwargs["Key"] == "originals/doc"
    client.copy_object.reset_mock()
    with pytest.raises(InvalidUpload):
        storage.promote_pdf("staging/doc", "originals/doc", 11)
    client.get_object.return_value = {"Body": io.BytesIO(b"<html")}
    with pytest.raises(InvalidUpload):
        storage.promote_pdf("staging/doc", "originals/doc", 10)
    client.copy_object.assert_not_called()


def test_storage_change_during_copy_and_unconfigured_fail_closed():
    client = Mock()
    client.head_object.return_value = {
        "ContentLength": 10,
        "ContentType": "application/pdf",
        "ETag": "version",
    }
    client.get_object.return_value = {"Body": io.BytesIO(b"%PDF-")}
    client.copy_object.side_effect = ClientError(
        {"Error": {"Code": "PreconditionFailed"}}, "CopyObject"
    )
    with pytest.raises(InvalidUpload):
        R2Storage(client, "private").promote_pdf("staging", "original", 10)
    with pytest.raises(StorageUnavailable):
        get_document_storage(Settings(_env_file=None))


def test_presigning_restricts_content_and_expiry():
    client = Mock()
    client.generate_presigned_url.return_value = "https://example.test/signed"
    storage = R2Storage(client, "private")
    storage.upload_url("staging/doc", 10)
    args = client.generate_presigned_url.call_args.kwargs
    assert args["Params"]["ContentLength"] == 10
    assert args["Params"]["ContentType"] == "application/pdf"
    assert args["ExpiresIn"] == 600
    storage.download_url("originals/doc", "Prayer guide.pdf")
    args = client.generate_presigned_url.call_args.kwargs
    assert args["ExpiresIn"] == 60
    assert args["Params"]["ResponseContentDisposition"].endswith("Prayer%20guide.pdf")
