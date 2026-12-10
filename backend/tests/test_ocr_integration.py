import os

import pymupdf
import pytest

from app.services.extraction.pdf import extract_pdf


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_OCR_TESTS") != "1", reason="Requires OCRmyPDF and Tesseract binaries"
)
def test_real_scanned_pdf_ocr(tmp_path):
    with pymupdf.open() as text_pdf:
        page = text_pdf.new_page()
        page.insert_text(
            (50, 100), "Father, bless our community with peace and wisdom.", fontsize=18
        )
        image = page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")
        with pymupdf.open() as scanned:
            scan_page = scanned.new_page()
            scan_page.insert_image(scan_page.rect, stream=image)
            source = tmp_path / "scan.pdf"
            scanned.save(source)
    original = source.read_bytes()
    pages = extract_pdf(source)
    assert pages[0].ocr_used
    assert "community" in pages[0].text.lower()
    assert pages[0].page_number == 1
    assert source.read_bytes() == original
