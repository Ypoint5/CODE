"""PDF text extraction helpers for lesson-scoped model context."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from app.errors import ValidationError


@dataclass(frozen=True)
class ExtractedPdfText:
    text: str
    page_count: int
    truncated: bool
    included_pages: tuple[int, ...]
    readable_page_count: int


def extract_pdf_text(path: Path, max_chars: int, focus_page: int | None = None) -> ExtractedPdfText:
    if max_chars < 1:
        raise ValidationError("max_chars must be positive")
    if not path.exists():
        raise ValidationError("PDF path does not exist")

    reader = PdfReader(str(path))
    page_count = len(reader.pages)
    if focus_page is not None and (focus_page < 1 or focus_page > page_count):
        raise ValidationError("focus_page is out of range")

    raw_texts = [(page.extract_text() or "").strip() for page in reader.pages]
    readable_page_count = sum(bool(text) for text in raw_texts)
    display_texts = [text or "not_available" for text in raw_texts]
    markers = [f"[lesson_page={index}]\n" for index in range(1, page_count + 1)]
    separator_chars = max(0, page_count - 1) * 2
    marker_chars = sum(len(marker) for marker in markers) + separator_chars

    if marker_chars >= max_chars:
        return _extract_priority_prefix(
            display_texts,
            markers,
            raw_texts,
            max_chars,
            focus_page,
            readable_page_count,
        )

    content_budget = max_chars - marker_chars
    base_budget = content_budget // max(1, page_count)
    snippets = [text[:base_budget] for text in display_texts]
    used_chars = marker_chars + sum(len(snippet) for snippet in snippets)
    remaining = max_chars - used_chars

    for page_number in _page_priority(page_count, focus_page):
        index = page_number - 1
        missing = display_texts[index][len(snippets[index]) :]
        if not missing or remaining <= 0:
            continue
        extra = missing[:remaining]
        snippets[index] += extra
        remaining -= len(extra)

    chunks = [f"{marker}{snippet}" for marker, snippet in zip(markers, snippets)]
    truncated = any(
        bool(raw_text) and len(snippet) < len(raw_text)
        for raw_text, snippet in zip(raw_texts, snippets)
    )
    return ExtractedPdfText(
        text="\n\n".join(chunks),
        page_count=page_count,
        truncated=truncated,
        included_pages=tuple(range(1, page_count + 1)),
        readable_page_count=readable_page_count,
    )


def _extract_priority_prefix(
    display_texts: list[str],
    markers: list[str],
    raw_texts: list[str],
    max_chars: int,
    focus_page: int | None,
    readable_page_count: int,
) -> ExtractedPdfText:
    chunks: list[str] = []
    included_pages: list[int] = []
    remaining = max_chars
    for page_number in _page_priority(len(display_texts), focus_page):
        block = f"{markers[page_number - 1]}{display_texts[page_number - 1]}"
        if chunks:
            block = "\n\n" + block
        if remaining <= 0:
            break
        chunks.append(block[:remaining])
        included_pages.append(page_number)
        remaining -= min(len(block), remaining)
    return ExtractedPdfText(
        text="".join(chunks),
        page_count=len(display_texts),
        truncated=True,
        included_pages=tuple(included_pages),
        readable_page_count=readable_page_count,
    )


def _page_priority(page_count: int, focus_page: int | None) -> list[int]:
    if focus_page is None:
        return list(range(1, page_count + 1))
    priority = [focus_page]
    for distance in range(1, page_count):
        for candidate in (focus_page - distance, focus_page + distance):
            if 1 <= candidate <= page_count and candidate not in priority:
                priority.append(candidate)
    return priority
