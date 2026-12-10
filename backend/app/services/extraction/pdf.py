import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pymupdf

# PyMuPDF exposes a partially typed native API; keep that boundary local.
pdf_api: Any = pymupdf


class ExtractionError(Exception):
    """Safe, actionable processing error; never contains PDF text or credentials."""


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int
    text: str
    ocr_used: bool
    needs_review: bool


def ocr_page(source: Path, target: Path, language: str) -> None:
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "ocrmypdf",
                "--force-ocr",
                "--output-type",
                "pdf",
                "--optimize",
                "0",
                "--jobs",
                "1",
                "--tesseract-timeout",
                "60",
                "--skip-big",
                "20",
                "--language",
                language,
                "--quiet",
                str(source),
                str(target),
            ],
            check=True,
            timeout=90,
            capture_output=True,
        )
    except subprocess.TimeoutExpired:
        raise ExtractionError("OCR timed out. Split this document into smaller files.") from None
    except (subprocess.CalledProcessError, OSError):
        raise ExtractionError(
            "OCR failed. Check the worker's OCRmyPDF and Tesseract installation."
        ) from None


def extract_pdf(
    path: Path,
    max_pages: int = 100,
    language: str = "eng",
    ocr: Callable[[Path, Path, str], None] = ocr_page,
) -> list[ExtractedPage]:
    try:
        document = pdf_api.open(path)
    except (RuntimeError, ValueError):
        raise ExtractionError("The PDF is malformed or unsupported.") from None
    with document:
        if not document.is_pdf or document.needs_pass:
            raise ExtractionError("Use an unencrypted PDF that can be opened without a password.")
        if not 0 < len(document) <= max_pages:
            raise ExtractionError(f"The PDF must contain between 1 and {max_pages} pages.")
        result = []
        total_chars = 0
        for index, page in enumerate(document):
            text = str(page.get_text("text", sort=True))
            # Sparse or damaged text with visual content needs OCR; blank pages stay blank.
            sparse = sum(c.isalnum() for c in text) < 40 or text.count(chr(65533)) > 3
            visual = bool(page.get_images()) or bool(page.get_drawings())
            used_ocr = sparse and visual
            if used_ocr:
                with TemporaryDirectory(prefix="prayerpath-ocr-") as directory:
                    source, target = Path(directory) / "page.pdf", Path(directory) / "ocr.pdf"
                    with pdf_api.open() as single:
                        single.insert_pdf(document, from_page=index, to_page=index)
                        single.save(source)
                    ocr(source, target, language)
                    with pdf_api.open(target) as recognized:
                        if len(recognized) != 1:
                            raise ExtractionError("OCR returned an unexpected page count.")
                        text = str(recognized[0].get_text("text", sort=True))
            total_chars += len(text)
            if len(text) > 30000 or total_chars > 1000000:
                raise ExtractionError("Extracted text exceeds processing limits. Split the PDF.")
            result.append(
                ExtractedPage(
                    index + 1,
                    text,
                    used_ocr,
                    sum(c.isalnum() for c in text) < 40 or chr(65533) in text,
                )
            )
        return result


def extract_isolated(path: Path, max_pages: int, language: str) -> list[ExtractedPage]:
    # Bound native PDF/OCR work independently from the API and worker lifetime.
    path = path.resolve()
    output = path.with_suffix(".pages.json")
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "app.services.extraction.pdf",
                str(path),
                str(output),
                str(max_pages),
                language,
            ],
            check=True,
            timeout=600,
            capture_output=True,
            cwd=Path(__file__).resolve().parents[3],
        )
        payload = json.loads(output.read_text(encoding="utf-8"))
        if "error" in payload:
            raise ExtractionError(payload["error"])
        return [ExtractedPage(**item) for item in payload["pages"]]
    except (subprocess.SubprocessError, OSError, ValueError):
        raise ExtractionError(
            "PDF extraction failed or exceeded the time limit. Check the worker."
        ) from None


if __name__ == "__main__":
    data: dict[str, object]
    try:
        pages = extract_pdf(Path(sys.argv[1]), int(sys.argv[3]), sys.argv[4])
        data = {"pages": [asdict(page) for page in pages]}
    except ExtractionError as error:
        data = {"error": str(error)}
    Path(sys.argv[2]).write_text(json.dumps(data), encoding="utf-8")
