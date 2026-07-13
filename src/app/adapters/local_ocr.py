"""Local text extraction with PyMuPDF and RapidOCR fallback."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.errors import ValidationError


@dataclass(frozen=True)
class ExtractedDocumentPage:
    page_number: int
    text: str
    method: str
    confidence: float
    image_path: str


def extract_document_pages(path: Path, output_dir: Path) -> list[ExtractedDocumentPage]:
    if not path.exists() or not path.is_file():
        raise ValidationError("Document path does not exist")
    output_dir.mkdir(parents=True, exist_ok=True)
    if path.suffix.casefold() == ".pdf":
        return _extract_pdf(path, output_dir)
    return [_extract_image(path, output_dir, 1)]


def _extract_pdf(path: Path, output_dir: Path) -> list[ExtractedDocumentPage]:
    pages: list[ExtractedDocumentPage] = []
    with pymupdf.open(path) as document:
        for index, page in enumerate(document, start=1):
            text = page.get_text("text").strip()
            image_path = output_dir / f"page-{index:04d}.png"
            if not image_path.exists():
                pixmap = page.get_pixmap(dpi=144, colorspace=pymupdf.csRGB, alpha=False, annots=True)
                image_path.write_bytes(pixmap.tobytes("png"))
            if len(text) >= 40:
                pages.append(ExtractedDocumentPage(index, text, "pdf_text", 1.0, str(image_path)))
                continue
            ocr_text, confidence = _run_ocr(image_path)
            pages.append(ExtractedDocumentPage(index, ocr_text or text, "rapidocr" if ocr_text else "unavailable", confidence, str(image_path)))
    return pages


def _extract_image(path: Path, output_dir: Path, page_number: int) -> ExtractedDocumentPage:
    image_path = output_dir / f"page-{page_number:04d}{path.suffix.casefold()}"
    if not image_path.exists():
        image_path.write_bytes(path.read_bytes())
    text, confidence = _run_ocr(image_path)
    return ExtractedDocumentPage(page_number, text, "rapidocr" if text else "unavailable", confidence, str(image_path))


def _run_ocr(path: Path) -> tuple[str, float]:
    try:
        try:
            from rapidocr import RapidOCR  # type: ignore[import-not-found]

            result = RapidOCR()(path)
            texts = list(getattr(result, "txts", ()) or ())
            scores = [float(item) for item in (getattr(result, "scores", ()) or ())]
            return "\n".join(str(item) for item in texts).strip(), sum(scores) / len(scores) if scores else 0.0
        except ImportError:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore[import-not-found]

            result, _elapsed = RapidOCR()(path)
            if not result:
                return "", 0.0
            texts = [str(item[1]) for item in result]
            scores = [float(item[2]) for item in result]
            return "\n".join(texts).strip(), sum(scores) / len(scores) if scores else 0.0
    except Exception:
        return "", 0.0
