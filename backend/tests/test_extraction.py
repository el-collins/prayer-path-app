import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pymupdf
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_accounts import headers
from test_documents import admin, documents, library_accounts, start  # noqa: F401

from app.api.v1.review import get_dispatcher
from app.core.config import Settings
from app.models import DocumentPage, ExtractionJob, SourcePrayerPoint
from app.services.extraction.identifier import (
    Identification,
    IdentifiedPoint,
    validate_identification,
)
from app.services.extraction.jobs import queue_identification, run_job
from app.services.extraction.pdf import ExtractedPage, ExtractionError, extract_pdf

TEXT = "Father, strengthen our community in love and faith. Acts 2:47"


def make_pdf(path, texts):
    with pymupdf.open() as pdf:
        for text in texts:
            page = pdf.new_page()
            page.insert_text((50, 50), text)
        pdf.save(path)


def test_pdf_text_preserves_page_numbers_and_blank_pages(tmp_path):
    path = tmp_path / "source.pdf"
    make_pdf(path, [TEXT, "", "Lord, guide our leaders with wisdom and compassion. James 1:5"])
    ocr = Mock()
    pages = extract_pdf(path, ocr=ocr)
    assert [page.page_number for page in pages] == [1, 2, 3]
    assert TEXT in pages[0].text
    assert pages[1].text == ""
    assert not pages[0].ocr_used
    ocr.assert_not_called()


def test_scanned_page_uses_ocr_copy_without_changing_original(tmp_path):
    path = tmp_path / "scan.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.draw_rect(pymupdf.Rect(20, 20, 200, 200))
        pdf.save(path)
    original = path.read_bytes()

    def ocr(source, target, language):
        assert source != path
        assert language == "eng"
        make_pdf(target, [TEXT])

    pages = extract_pdf(path, ocr=ocr)
    assert pages[0].ocr_used
    assert TEXT in pages[0].text
    assert path.read_bytes() == original


def test_invalid_encrypted_and_page_limit_fail(tmp_path):
    path = tmp_path / "invalid.pdf"
    path.write_bytes(b"not a PDF")
    with pytest.raises(ExtractionError):
        extract_pdf(path)
    make_pdf(tmp_path / "long.pdf", [TEXT, TEXT])
    with pytest.raises(ExtractionError, match="between"):
        extract_pdf(tmp_path / "long.pdf", max_pages=1)
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(
            tmp_path / "locked.pdf",
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="owner",
            user_pw="secret",
        )
    with pytest.raises(ExtractionError, match="unencrypted"):
        extract_pdf(tmp_path / "locked.pdf")


def identification(text=TEXT):
    return Identification(
        items=[
            IdentifiedPoint(
                source_text=text,
                scripture_references=["Acts 2:47"],
                confidence=0.9,
                review_note=None,
            )
        ]
    )


def test_identification_rejects_hallucinated_text_references_and_duplicates():
    assert validate_identification(identification(), TEXT).items[0].source_text == TEXT
    with pytest.raises(ExtractionError, match="absent"):
        validate_identification(identification("Invented prayer"), TEXT)


def test_identification_tolerates_whitespace_only_differences_from_small_models():
    # Self-hosted/small models reliably collapse line breaks and run-together
    # spacing when quoting text back, even though the words are unchanged.
    wrapped_page = "Father, strengthen our\nour  community in   love and\nfaith. Acts 2:47"
    reflowed_point = identification("Father, strengthen our our community in love and faith.")
    assert validate_identification(reflowed_point, wrapped_page).items[0].source_text
    result = identification()
    result.items[0].scripture_references = ["John 3:16"]
    with pytest.raises(ExtractionError, match="scripture"):
        validate_identification(result, TEXT)
    result = identification()
    result.items.append(result.items[0])
    with pytest.raises(ExtractionError, match="duplicate"):
        validate_identification(result, TEXT)


@pytest.fixture
def processing(documents):  # noqa: F811
    client, engine, storage, payload = documents
    document = start(client, payload)
    doc_id = document["id"]
    client.post(f"/api/v1/admin/documents/{doc_id}/complete-upload", headers=headers())
    dispatcher = Mock()
    client.app.dependency_overrides[get_dispatcher] = lambda: dispatcher
    return client, engine, storage, payload, doc_id, dispatcher


def test_extraction_queue_idempotency_and_completed_worker_redelivery(processing):
    client, engine, storage, _, doc_id, dispatcher = processing
    path = f"/api/v1/admin/documents/{doc_id}/process/extract"
    response = client.post(path, headers=headers())
    assert response.status_code == 200
    assert client.post(path, headers=headers()).json()["id"] == response.json()["id"]
    dispatcher.assert_called_once()
    job_id, token = map(uuid.UUID, dispatcher.call_args.args)
    extractor = Mock(return_value=[ExtractedPage(1, TEXT, False, False)])
    for _ in range(2):
        run_job(engine, Settings(_env_file=None), job_id, token, storage, extractor=extractor)
    extractor.assert_called_once()
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(DocumentPage)) == 1
        assert db.get(ExtractionJob, job_id).status == "completed"
    assert (
        client.get(f"/api/v1/admin/documents/{doc_id}/pages", headers=headers()).json()[0]["text"]
        == TEXT
    )


def test_queue_failure_and_expired_attempt_can_retry(processing):
    client, engine, _, _, doc_id, dispatcher = processing
    path = f"/api/v1/admin/documents/{doc_id}/process/extract"
    dispatcher.side_effect = RuntimeError("broker private error")
    response = client.post(path, headers=headers())
    assert response.status_code == 503
    assert "private error" not in response.text
    dispatcher.side_effect = None
    assert client.post(path, headers=headers()).status_code == 200
    with Session(engine) as db:
        job = db.scalar(select(ExtractionJob))
        previous = job.run_token
        job.status = "running"
        job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert client.post(path, headers=headers()).status_code == 200
    with Session(engine) as db:
        assert db.scalar(select(ExtractionJob)).run_token != previous


def test_identification_retry_keeps_completed_pages_and_reviewed_points(processing):
    client, engine, storage, _, doc_id, _ = processing
    with Session(engine) as db:
        pages = [
            DocumentPage(
                document_id=uuid.UUID(doc_id),
                page_number=n,
                text=TEXT,
                ocr_used=False,
                needs_review=False,
            )
            for n in (1, 2)
        ]
        db.add_all(pages)
        job = ExtractionJob(
            document_id=uuid.UUID(doc_id),
            kind="identify",
            requested_by=uuid.UUID(client.get("/api/v1/me", headers=headers()).json()["id"]),
            run_token=uuid.uuid4(),
        )
        db.add(job)
        db.commit()
        job_id, token = job.id, job.run_token
    provider = Mock(provider="test", model="fixture")
    provider.identify.side_effect = [identification(), ExtractionError("Transient failure")]
    run_job(engine, Settings(_env_file=None), job_id, token, storage, provider)
    with Session(engine) as db:
        assert db.get(ExtractionJob, job_id).status == "failed"
        assert db.scalar(select(func.count()).select_from(SourcePrayerPoint)) == 1
        point = db.scalar(select(SourcePrayerPoint))
        point.review_status = "approved"
        point.approved_display_text = "Reviewed wording"
        job = db.get(ExtractionJob, job_id)
        job.status = "queued"
        job.run_token = token = uuid.uuid4()
        db.commit()
    provider.identify.side_effect = [identification()]
    run_job(engine, Settings(_env_file=None), job_id, token, storage, provider)
    with Session(engine) as db:
        assert db.get(ExtractionJob, job_id).status == "completed"
        assert db.get(ExtractionJob, job_id).completed_pages == 2
        assert db.scalar(select(func.count()).select_from(SourcePrayerPoint)) == 2
        assert (
            db.scalar(
                select(SourcePrayerPoint).where(SourcePrayerPoint.review_status == "approved")
            ).approved_display_text
            == "Reviewed wording"
        )


def test_identify_auto_chains_after_extract_only_when_ai_is_configured(
    processing, monkeypatch  # noqa: F811
):
    client, engine, _, _, doc_id, _ = processing
    requested_by = uuid.UUID(client.get("/api/v1/me", headers=headers()).json()["id"])

    # No AI provider configured (the test default): auto-chain is a no-op,
    # exactly like a real deployment that only wants manual/OCR review.
    sent = Mock()
    monkeypatch.setattr("app.services.extraction.jobs.celery_app.send_task", sent)
    queue_identification(engine, uuid.UUID(doc_id), requested_by, Settings(_env_file=None))
    sent.assert_not_called()
    with Session(engine) as db:
        assert db.scalar(select(ExtractionJob).where(ExtractionJob.kind == "identify")) is None

    # AI provider configured: auto-chain queues an identify job and dispatches it,
    # so an admin never has to click "Identify prayers" by hand after extraction.
    monkeypatch.setattr("app.services.extraction.jobs.get_identifier", lambda settings: Mock())
    queue_identification(engine, uuid.UUID(doc_id), requested_by, Settings(_env_file=None))
    sent.assert_called_once()
    with Session(engine) as db:
        job = db.scalar(select(ExtractionJob).where(ExtractionJob.kind == "identify"))
        assert job is not None
        assert job.status == "queued"
        assert job.requested_by == requested_by


def test_isolated_extractor_runs_real_pdf_subprocess(tmp_path):
    from app.services.extraction.pdf import extract_isolated

    path = tmp_path / "source.pdf"
    make_pdf(path, [TEXT])
    pages = extract_isolated(path, 10, "eng")
    assert pages[0].page_number == 1
    assert TEXT in pages[0].text


def test_old_queued_message_cannot_run_after_retry(processing):
    client, engine, storage, _, doc_id, dispatcher = processing
    path = f"/api/v1/admin/documents/{doc_id}/process/extract"
    client.post(path, headers=headers())
    job_id, stale_token = map(uuid.UUID, dispatcher.call_args.args)
    with Session(engine) as db:
        job = db.get(ExtractionJob, job_id)
        job.run_token = uuid.uuid4()
        db.commit()
    extractor = Mock()
    run_job(engine, Settings(_env_file=None), job_id, stale_token, storage, extractor=extractor)
    extractor.assert_not_called()


def test_json_adapter_validates_contract_and_hides_provider_errors(monkeypatch):
    import httpx

    from app.services.extraction.identifier import get_identifier

    settings = Settings(
        _env_file=None,
        ai_provider="json_http",
        ai_extraction_endpoint="https://gateway.example/extract",
        ai_model="configured-model",
        ai_api_key="test-only",
    )
    response = httpx.Response(
        200,
        json=identification().model_dump(),
        request=httpx.Request("POST", settings.ai_extraction_endpoint),
    )
    request = Mock(return_value=response)
    monkeypatch.setattr(httpx, "post", request)
    result = get_identifier(settings).identify(TEXT, 4)
    assert result.items[0].source_text == TEXT
    assert request.call_args.kwargs["json"]["page_number"] == 4
    assert request.call_args.kwargs["follow_redirects"] is False
    request.return_value = httpx.Response(
        500, text="private-provider-response", request=response.request
    )
    with pytest.raises(ExtractionError) as error:
        get_identifier(settings).identify(TEXT, 4)
    assert "private-provider-response" not in str(error.value)


def test_ollama_adapter_calls_native_chat_api_and_strips_code_fences(monkeypatch):
    import httpx

    from app.services.extraction.identifier import get_identifier

    settings = Settings(
        _env_file=None,
        ai_provider="ollama",
        ai_extraction_endpoint="https://ollama.example.com",
        ai_model="qwen2.5:3b",
        ai_api_key="test-only-key",
    )
    body = f"```json\n{identification().model_dump_json()}\n```"
    response = httpx.Response(
        200,
        json={"message": {"role": "assistant", "content": body}},
        request=httpx.Request("POST", "https://ollama.example.com/api/chat"),
    )
    request = Mock(return_value=response)
    monkeypatch.setattr(httpx, "post", request)
    result = get_identifier(settings).identify(TEXT, 4)
    assert result.items[0].source_text == TEXT
    assert request.call_args.args[0] == "https://ollama.example.com/api/chat"
    assert request.call_args.kwargs["headers"]["x-api-key"] == "test-only-key"
    assert request.call_args.kwargs["json"]["format"] == "json"
    assert request.call_args.kwargs["json"]["model"] == "qwen2.5:3b"
    request.return_value = httpx.Response(
        200,
        json={"message": {"role": "assistant", "content": "not json"}},
        request=response.request,
    )
    with pytest.raises(ExtractionError):
        get_identifier(settings).identify(TEXT, 4)
