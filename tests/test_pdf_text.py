from app.adapters import pdf_text


class _Page:
    def __init__(self, text: str) -> None:
        self._text = text

    def extract_text(self) -> str:
        return self._text


class _Reader:
    def __init__(self, _path: str) -> None:
        self.pages = [_Page("A" * 200), _Page("B" * 200), _Page("C" * 200)]


def test_pdf_text_keeps_page_markers_and_prioritizes_visible_page(tmp_path, monkeypatch) -> None:
    path = tmp_path / "lesson.pdf"
    path.write_bytes(b"placeholder")
    monkeypatch.setattr(pdf_text, "PdfReader", _Reader)

    extracted = pdf_text.extract_pdf_text(path, max_chars=180, focus_page=2)

    assert extracted.included_pages == (1, 2, 3)
    assert extracted.readable_page_count == 3
    assert all(f"[lesson_page={page}]" in extracted.text for page in (1, 2, 3))
    assert extracted.text.count("B") > extracted.text.count("A")
    assert extracted.truncated is True


def test_pdf_text_tiny_budget_reports_truncation(tmp_path, monkeypatch) -> None:
    path = tmp_path / "lesson.pdf"
    path.write_bytes(b"placeholder")
    monkeypatch.setattr(pdf_text, "PdfReader", _Reader)

    extracted = pdf_text.extract_pdf_text(path, max_chars=10, focus_page=3)

    assert extracted.truncated is True
    assert extracted.included_pages == (3,)
