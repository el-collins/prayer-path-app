import io
from xml.sax.saxutils import escape

from docx import Document
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from app.models import Programme, ProgrammeDay, ProgrammePrayer

DayExport = tuple[ProgrammeDay, list[ProgrammePrayer]]


def cover_lines(programme: Programme, note: str | None) -> list[str]:
    lines = [
        f"{programme.total_days} days · {programme.prayers_per_day} prayers per day · "
        f"{programme.distribution_strategy} arrangement · {programme.generation_mode}",
    ]
    if programme.topic:
        lines.append(f"Topic: {programme.topic}")
    if note:
        lines.append(note)
    return lines


def attribution(prayer: ProgrammePrayer) -> str:
    if prayer.content_type == "ai_generated":
        return f"AI-generated · Inspired by {prayer.source_guide_title}"
    return (
        f"Original source · {prayer.source_guide_title}, "
        f"{prayer.source_document_title}, page {prayer.source_page}"
    )


def render_pdf(programme: Programme, days: list[DayExport], note: str | None) -> bytes:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=LETTER, title=programme.name, author="PrayerPath"
    )
    styles = getSampleStyleSheet()
    body = [Paragraph(escape(programme.name), styles["Title"])]
    for line in cover_lines(programme, note):
        body.append(Paragraph(escape(line), styles["Italic" if line == note else "Normal"]))
    for day, prayers in days:
        body.append(PageBreak())
        body.append(Paragraph(f"Day {day.day_number}", styles["Heading1"]))
        for prayer in prayers:
            body.append(Paragraph(escape(prayer.text_snapshot), styles["BodyText"]))
            if prayer.scripture_references:
                body.append(
                    Paragraph(escape(" | ".join(prayer.scripture_references)), styles["Italic"])
                )
            body.append(Paragraph(escape(attribution(prayer)), styles["Normal"]))
            body.append(Spacer(1, 10))

    def footer(canvas: object, doc: SimpleDocTemplate) -> None:
        canvas.setFont("Helvetica", 8)  # type: ignore[attr-defined]
        canvas.drawRightString(  # type: ignore[attr-defined]
            doc.pagesize[0] - 0.75 * inch, 0.5 * inch, f"Page {doc.page}"
        )

    document.build(body, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def render_docx(programme: Programme, days: list[DayExport], note: str | None) -> bytes:
    document = Document()
    document.add_heading(programme.name, level=0)
    for line in cover_lines(programme, note):
        paragraph = document.add_paragraph()
        run = paragraph.add_run(line)
        run.italic = line == note
    for day, prayers in days:
        document.add_page_break()  # type: ignore[no-untyped-call]
        document.add_heading(f"Day {day.day_number}", level=1)
        for prayer in prayers:
            document.add_paragraph(prayer.text_snapshot)
            if prayer.scripture_references:
                reference = document.add_paragraph()
                reference.add_run(" | ".join(prayer.scripture_references)).italic = True
            document.add_paragraph(attribution(prayer))
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
