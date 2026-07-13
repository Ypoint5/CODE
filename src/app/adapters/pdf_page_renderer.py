"""Render one exact lesson PDF page for the local classroom."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.errors import ValidationError


@dataclass(frozen=True)
class RenderedPdfPage:
    content: bytes
    page_number: int
    page_count: int
    width: int
    height: int


def render_pdf_page(path: Path, page_number: int, dpi: int = 144) -> RenderedPdfPage:
    if not path.exists() or not path.is_file():
        raise ValidationError("PDF path does not exist")
    if path.suffix.lower() != ".pdf":
        raise ValidationError("Page rendering requires a PDF")
    if dpi < 72 or dpi > 216:
        raise ValidationError("PDF render DPI must be between 72 and 216")

    try:
        with pymupdf.open(path) as document:
            page_count = len(document)
            if page_number < 1 or page_number > page_count:
                raise ValidationError("PDF page number is out of range")
            pixmap = document[page_number - 1].get_pixmap(
                dpi=dpi,
                colorspace=pymupdf.csRGB,
                alpha=False,
                annots=True,
            )
            return RenderedPdfPage(
                content=pixmap.tobytes("png"),
                page_number=page_number,
                page_count=page_count,
                width=pixmap.width,
                height=pixmap.height,
            )
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError("PDF page could not be rendered") from exc
