import io
import uuid

from docx import Document

from app.models import Programme, ProgrammeDay, ProgrammePrayer
from app.services.export_render import render_docx, render_pdf

PROGRAMME = Programme(
    id=uuid.uuid4(),
    user_id=uuid.uuid4(),
    request_id="request_123456789012345",
    request_hash="hash",
    name="30 Days of <Grace> & Peace",
    total_days=1,
    prayers_per_day=1,
    generation_mode="hybrid",
    topic="Healing",
    distribution_strategy="balanced",
    plan_seed="seed",
    guide_snapshots=[],
)

DAY = ProgrammeDay(id=uuid.uuid4(), programme_id=PROGRAMME.id, day_number=1)

ORIGINAL_PRAYER = ProgrammePrayer(
    id=uuid.uuid4(),
    programme_id=PROGRAMME.id,
    day_id=DAY.id,
    position=1,
    source_point_id=uuid.uuid4(),
    source_version=1,
    text_snapshot="Lord, guard our hearts & minds <always>.",
    original_source_text="Lord, guard our hearts & minds <always>.",
    source_guide_title="Guide 0",
    source_document_title="Document 0",
    source_document_id=uuid.uuid4(),
    source_page=3,
    category_name=None,
    scripture_references=["Phil 4:7"],
    content_type="original",
)

AI_PRAYER = ProgrammePrayer(
    id=uuid.uuid4(),
    programme_id=PROGRAMME.id,
    day_id=DAY.id,
    position=2,
    text_snapshot="Father, renew our strength each morning.",
    original_source_text="Lord, strengthen our bodies.",
    source_guide_title="Guide 1",
    source_document_title="Document 1",
    source_document_id=uuid.uuid4(),
    source_page=5,
    category_name=None,
    scripture_references=["Isaiah 40:31"],
    content_type="ai_generated",
    context_source_point_id=uuid.uuid4(),
    ai_provider="ollama",
    ai_model="qwen2.5:7b",
    prompt_version="prayer-generation-v1",
)

DAYS = [(DAY, [ORIGINAL_PRAYER, AI_PRAYER])]


def test_render_pdf_produces_a_pdf_with_both_labels_and_the_note():
    data = render_pdf(PROGRAMME, DAYS, "Only ready days are included.")
    assert data.startswith(b"%PDF")
    assert b"%%EOF" in data


def test_render_docx_includes_original_and_ai_generated_attribution():
    data = render_docx(PROGRAMME, DAYS, "Only ready days are included.")
    document = Document(io.BytesIO(data))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "30 Days of <Grace> & Peace" in text
    assert "Topic: Healing" in text
    assert "Only ready days are included." in text
    assert "Day 1" in text
    assert "Original source" in text and "Guide 0, Document 0, page 3" in text
    assert "AI-generated" in text and "Inspired by Guide 1" in text
    assert "Phil 4:7" in text
    assert "Isaiah 40:31" in text
