from pypdf import PdfWriter
import pytest

from app.adapters.pdf_page_renderer import render_pdf_page
from app.errors import ValidationError


def _write_blank_pdf(path) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=500)
    writer.add_blank_page(width=600, height=400)
    with path.open("wb") as stream:
        writer.write(stream)


def test_render_pdf_page_returns_one_exact_png_page(tmp_path) -> None:
    path = tmp_path / "lesson.pdf"
    _write_blank_pdf(path)

    rendered = render_pdf_page(path, 2, dpi=96)

    assert rendered.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert rendered.page_number == 2
    assert rendered.page_count == 2
    assert rendered.width == 800
    assert rendered.height == 534


def test_render_pdf_page_rejects_out_of_range_page(tmp_path) -> None:
    path = tmp_path / "lesson.pdf"
    _write_blank_pdf(path)

    with pytest.raises(ValidationError, match="out of range"):
        render_pdf_page(path, 3)
