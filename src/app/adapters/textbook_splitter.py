"""Split uploaded textbook PDFs into lesson PDFs using PDF outlines."""

from __future__ import annotations

import json
import hashlib
import re
import shutil
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter

from app.adapters.local_uploads import StoredUpload
from app.core.models import Subject
from app.core.subject_detection import detect_textbook_metadata
from app.errors import ValidationError


LESSON_OUTPUT_DIR = Path("data/processed/textbook_lessons")
MAX_TOC_SCAN_PAGES = 16
MAX_TOC_CONTINUATION_PAGES = 5
MAX_PRINTED_PAGE_OFFSET = 40
SPLIT_VALIDATION_VERSION = "1"


@dataclass(frozen=True)
class UncoveredPageClassification:
    page_number: int
    category: str
    evidence: str
    confidence: float


@dataclass(frozen=True)
class SplitValidationReport:
    validator_version: str
    source_fingerprint: str
    source_page_count: int
    covered_ranges: tuple[tuple[int, int], ...]
    covered_page_count: int
    expected_output_page_count: int
    actual_output_page_count: int
    internal_gap_pages: tuple[int, ...]
    duplicate_pages: tuple[int, ...]
    out_of_range_pages: tuple[int, ...]
    output_page_mismatches: tuple[str, ...]
    leading_uncovered_pages: tuple[int, ...]
    trailing_uncovered_pages: tuple[int, ...]
    uncovered_pages: tuple[UncoveredPageClassification, ...]
    validated_at: str


@dataclass(frozen=True)
class LessonPdf:
    lesson_id: str
    title: str
    page_start: int
    page_end: int
    pdf_path: str
    status: str


@dataclass(frozen=True)
class TextbookManifest:
    upload_id: str
    original_filename: str
    subject: str
    source_pdf_path: str
    output_dir: str
    status: str
    created_at: str
    lessons: list[LessonPdf]
    split_method: str = "unknown"
    grade_level: str = "unknown"
    school_stage: str = "unknown"
    publisher: str = ""
    edition: str = ""
    volume: str = ""
    general_teaching_mode: str = ""
    metadata_confidence: float = 0.0
    metadata_status: str = "waiting_model"
    metadata_evidence: tuple[str, ...] = ()
    split_validation: SplitValidationReport | None = None


@dataclass(frozen=True)
class _TocCandidate:
    title: str
    match_title: str
    printed_page: int
    range_start_printed_page: int | None = None


@dataclass(frozen=True)
class _ParsedToc:
    candidates: list[_TocCandidate]
    terminal_printed_page: int | None


@dataclass(frozen=True)
class _ResolvedLessonEntries:
    entries: list[tuple[str, int]]
    last_end_page: int


@dataclass(frozen=True)
class _TextFragment:
    text: str
    x: float
    y: float


def split_textbook_pdf(record: StoredUpload, output_root: Path = LESSON_OUTPUT_DIR) -> TextbookManifest:
    source = Path(record.stored_path)
    if source.suffix.lower() != ".pdf":
        metadata = detect_textbook_metadata(record.original_filename, record.note)
        return _write_manifest(
            TextbookManifest(
                upload_id=record.upload_id,
                original_filename=record.original_filename,
                subject=metadata.subject.value,
                source_pdf_path=str(source),
                output_dir=str(output_root / record.upload_id),
                status="not_pdf",
                created_at=_now(),
                lessons=[],
                split_method="not_applicable",
                **_metadata_manifest_fields(metadata),
            ),
            output_root,
        )
    if not source.exists():
        raise ValidationError(f"Source PDF does not exist: {source}")

    try:
        reader = PdfReader(str(source))
    except Exception as exc:
        raise ValidationError("PDF could not be read") from exc
    if len(reader.pages) == 0:
        raise ValidationError("PDF has no pages")

    metadata_sample = "\n".join(_extract_page_text(page) for page in reader.pages[:MAX_TOC_SCAN_PAGES])
    metadata = detect_textbook_metadata(record.original_filename, f"{record.note}\n{metadata_sample}")

    output_dir = output_root / record.upload_id
    output_dir.mkdir(parents=True, exist_ok=True)

    outline_entries = _extract_outline_entries(reader)
    printed_entries = _extract_printed_toc_entries(reader, metadata.subject, outline_entries)
    if printed_entries and len(printed_entries.entries) >= len(outline_entries):
        selected_entries = printed_entries
        split_method = "printed_toc"
    elif outline_entries:
        selected_entries = _ResolvedLessonEntries(
            entries=outline_entries,
            last_end_page=len(reader.pages) - 1,
        )
        split_method = "outline"
    else:
        selected_entries = None
        split_method = "full_book_fallback"

    if selected_entries is None:
        lesson_path = output_dir / "lesson-001-full-book.pdf"
        shutil.copyfile(source, lesson_path)
        manifest = TextbookManifest(
            upload_id=record.upload_id,
            original_filename=record.original_filename,
            subject=metadata.subject.value,
            source_pdf_path=str(source),
            output_dir=str(output_dir),
            status="needs_manual_toc",
            created_at=_now(),
            lessons=[
                LessonPdf(
                    lesson_id="lesson-001",
                    title="Full textbook - manual table of contents needed",
                    page_start=1,
                    page_end=len(reader.pages),
                    pdf_path=str(lesson_path),
                    status="needs_review",
                )
            ],
            split_method=split_method,
            **_metadata_manifest_fields(metadata),
        )
        return _write_manifest(manifest, output_root)

    lessons: list[LessonPdf] = []
    for index, (title, start_page) in enumerate(selected_entries.entries):
        next_start = (
            selected_entries.entries[index + 1][1]
            if index + 1 < len(selected_entries.entries)
            else selected_entries.last_end_page + 1
        )
        end_page = next_start - 1
        if start_page >= len(reader.pages):
            continue
        if end_page < start_page:
            continue
        safe_title = _safe_slug(title) or f"lesson-{index + 1:03d}"
        lesson_id = f"lesson-{index + 1:03d}"
        lesson_path = output_dir / f"{lesson_id}-{safe_title}.pdf"
        _write_page_range(reader, lesson_path, start_page, end_page)
        lessons.append(
            LessonPdf(
                lesson_id=lesson_id,
                title=title,
                page_start=start_page + 1,
                page_end=end_page + 1,
                pdf_path=str(lesson_path),
                status="ready",
            )
        )

    manifest = TextbookManifest(
        upload_id=record.upload_id,
        original_filename=record.original_filename,
        subject=metadata.subject.value,
        source_pdf_path=str(source),
        output_dir=str(output_dir),
        status="ready" if lessons else "needs_manual_toc",
        created_at=_now(),
        lessons=lessons,
        split_method=split_method,
        **_metadata_manifest_fields(metadata),
    )
    return _write_manifest(validate_textbook_manifest(manifest), output_root)


def list_textbook_manifests(output_root: Path = LESSON_OUTPUT_DIR) -> list[TextbookManifest]:
    if not output_root.exists():
        return []
    manifests = [load_manifest(path) for path in output_root.glob("*/manifest.json")]
    return sorted(manifests, key=lambda item: item.created_at, reverse=True)


def get_manifest(upload_id: str, output_root: Path = LESSON_OUTPUT_DIR) -> TextbookManifest | None:
    safe_id = _safe_component(upload_id)
    path = output_root / safe_id / "manifest.json"
    if not path.exists():
        return None
    return load_manifest(path)


def revalidate_textbook_manifest(
    manifest: TextbookManifest,
    *,
    output_root: Path = LESSON_OUTPUT_DIR,
) -> TextbookManifest:
    """Revalidate existing formal lesson outputs without splitting or deleting files."""

    if not manifest.lessons or any(lesson.status != "ready" for lesson in manifest.lessons):
        return manifest
    validated = validate_textbook_manifest(manifest)
    return _write_manifest(validated, output_root)


def load_manifest(path: Path) -> TextbookManifest:
    data = json.loads(path.read_text(encoding="utf-8"))
    lessons = [LessonPdf(**lesson) for lesson in data.get("lessons", [])]
    split_validation = _load_split_validation(data.get("split_validation"))
    metadata_values = {
        "grade_level": data.get("grade_level", "unknown"),
        "school_stage": data.get("school_stage", "unknown"),
        "publisher": data.get("publisher", ""),
        "edition": data.get("edition", ""),
        "volume": data.get("volume", ""),
        "general_teaching_mode": data.get("general_teaching_mode", ""),
        "metadata_confidence": float(data.get("metadata_confidence", 0)),
        "metadata_status": data.get("metadata_status", "waiting_model"),
        "metadata_evidence": tuple(data.get("metadata_evidence", [])),
    }
    if "school_stage" not in data:
        source_path = Path(data["source_pdf_path"])
        modified_ns = source_path.stat().st_mtime_ns if source_path.exists() else 0
        metadata = _legacy_manifest_metadata(str(source_path), data["original_filename"], modified_ns)
        metadata_values = _metadata_manifest_fields(metadata)
    return TextbookManifest(
        upload_id=data["upload_id"],
        original_filename=data["original_filename"],
        subject=data["subject"],
        source_pdf_path=data["source_pdf_path"],
        output_dir=data["output_dir"],
        status=data["status"],
        created_at=data["created_at"],
        lessons=lessons,
        split_method=data.get("split_method", "legacy"),
        split_validation=split_validation,
        **metadata_values,
    )


@lru_cache(maxsize=64)
def _legacy_manifest_metadata(source_path_value: str, original_filename: str, modified_ns: int):
    del modified_ns
    source_path = Path(source_path_value)
    sample = ""
    if source_path.exists() and source_path.suffix.lower() == ".pdf":
        try:
            reader = PdfReader(str(source_path))
            sample = "\n".join(_extract_page_text(page) for page in reader.pages[:MAX_TOC_SCAN_PAGES])
        except Exception:
            sample = ""
    return detect_textbook_metadata(original_filename, sample)


def resolve_lesson_pdf(upload_id: str, lesson_id: str, output_root: Path = LESSON_OUTPUT_DIR) -> Path | None:
    manifest = get_manifest(upload_id, output_root=output_root)
    if not manifest:
        return None
    for lesson in manifest.lessons:
        if lesson.lesson_id == lesson_id:
            path = Path(lesson.pdf_path)
            if path.exists():
                return path
    return None


def _extract_outline_entries(reader: PdfReader) -> list[tuple[str, int]]:
    raw_entries: list[tuple[str, int]] = []

    def walk(items: Any) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item)
                continue
            title = str(getattr(item, "title", "") or "").strip()
            if not title:
                continue
            try:
                page_index = reader.get_destination_page_number(item)
            except Exception:
                continue
            if page_index < 0:
                continue
            raw_entries.append((title, page_index))

    try:
        walk(reader.outline)
    except Exception:
        return []

    deduped: list[tuple[str, int]] = []
    seen_pages: set[int] = set()
    for title, page_index in sorted(raw_entries, key=lambda item: item[1]):
        title = _clean_outline_title(title)
        if not title:
            continue
        if page_index in seen_pages:
            continue
        seen_pages.add(page_index)
        deduped.append((title, page_index))
    return deduped


def _extract_printed_toc_entries(
    reader: PdfReader,
    subject: Subject,
    outline_entries: list[tuple[str, int]] | None = None,
) -> _ResolvedLessonEntries | None:
    toc_pages = _find_toc_pages(reader)
    if not toc_pages:
        return None

    lines = [
        line
        for page_index in toc_pages
        for line in _extract_page_text(reader.pages[page_index]).splitlines()
        if line.strip()
    ]
    if subject == Subject.MATH:
        parsed = _parse_math_toc_lines(lines)
    elif subject == Subject.CHINESE:
        parsed = _parse_chinese_toc_lines(lines)
    elif subject == Subject.ENGLISH:
        parsed = _parse_english_toc_pages([reader.pages[index] for index in toc_pages])
    else:
        parsed = _parse_generic_toc_lines(lines)

    if len(parsed.candidates) < 2:
        return None
    offset = _infer_printed_page_offset(reader, parsed.candidates, toc_pages[-1])
    if offset is None:
        return None

    entries: list[tuple[str, int]] = []
    seen_starts: set[int] = set()
    for candidate in parsed.candidates:
        range_start = candidate.range_start_printed_page or candidate.printed_page
        start_page = range_start + offset - 1
        if start_page <= toc_pages[-1] or start_page >= len(reader.pages) or start_page in seen_starts:
            continue
        seen_starts.add(start_page)
        entries.append((candidate.title, start_page))
    entries.sort(key=lambda item: item[1])
    if subject == Subject.MATH:
        entries = _include_math_chapter_intros(entries, outline_entries or [])
    if len(entries) < 2:
        return None

    last_end_page = len(reader.pages) - 1
    if parsed.terminal_printed_page is not None:
        terminal_page = parsed.terminal_printed_page + offset - 1
        if entries[-1][1] < terminal_page < len(reader.pages):
            last_end_page = terminal_page - 1
    if last_end_page < entries[-1][1]:
        return None
    return _ResolvedLessonEntries(entries=entries, last_end_page=last_end_page)


def _find_toc_pages(reader: PdfReader) -> list[int]:
    scan_limit = min(len(reader.pages), MAX_TOC_SCAN_PAGES)
    start_page: int | None = None
    text_cache: dict[int, str] = {}
    for page_index in range(scan_limit):
        text = _extract_page_text(reader.pages[page_index])
        text_cache[page_index] = text
        compact = re.sub(r"\s+", "", text).casefold()
        if "\u76ee\u5f55" in compact or "contents" in compact:
            start_page = page_index
            break
    if start_page is None:
        return []

    toc_pages = [start_page]
    continuation_end = min(
        len(reader.pages),
        start_page + MAX_TOC_CONTINUATION_PAGES + 1,
    )
    for page_index in range(start_page + 1, continuation_end):
        text = text_cache.get(page_index) or _extract_page_text(reader.pages[page_index])
        if not _looks_like_toc_continuation(text):
            break
        toc_pages.append(page_index)
    return toc_pages


def _looks_like_toc_continuation(text: str) -> bool:
    compact = re.sub(r"\s+", "", text).casefold()
    lower = text.casefold()
    lines = [_normalize_line(line) for line in text.splitlines() if line.strip()]
    trailing_numbers = sum(bool(re.search(r"\d{1,3}$", line)) for line in lines)
    page_references = len(re.findall(r"\bp\.?\s*\d{1,3}\b", lower))
    return (
        "\u76ee\u5f55" in compact
        or "section b" in lower
        or "over to" in lower
        or "unit section a" in lower
        or page_references >= 2
        or trailing_numbers >= 4
    )


def _parse_math_toc_lines(lines: list[str]) -> _ParsedToc:
    candidates: list[_TocCandidate] = []
    all_pages: list[int] = []
    chapter = ""
    for raw_line in lines:
        line = _normalize_line(raw_line)
        chapter_match = re.match(
            r"^(\u7b2c[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\u767e\d]+\u7ae0)\s+(.+)$",
            line,
        )
        if chapter_match:
            chapter = f"{chapter_match.group(1)} {chapter_match.group(2)}"
            continue

        page_match = re.search(r"(\d{1,3})$", line)
        if page_match:
            all_pages.append(int(page_match.group(1)))
        entry_match = re.match(r"^(\d{1,2})\s+(.+?)\s+(\d{1,3})$", line)
        if not entry_match:
            continue
        number, body, printed_page = entry_match.groups()
        title = re.split(r"[.\u2026\u00b7]{2,}", body, maxsplit=1)[0].strip()
        if not title:
            continue
        display_title = f"{chapter} - {number} {title}" if chapter else f"{number} {title}"
        candidates.append(
            _TocCandidate(
                title=display_title,
                match_title=title,
                printed_page=int(printed_page),
            )
        )
    return _parsed_toc(candidates, all_pages)


def _parse_chinese_toc_lines(lines: list[str]) -> _ParsedToc:
    candidates: list[_TocCandidate] = []
    all_pages: list[int] = []
    expected_number = 1
    last_printed_page = 0
    pending_marker = ""
    pending_parts: list[str] = []
    pending_range_start: int | None = None

    def add_candidate(marker: str, parts: list[str], printed_page: int) -> bool:
        nonlocal expected_number, last_printed_page, pending_marker, pending_parts, pending_range_start
        title = _clean_chinese_lesson_title(parts)
        if not title or printed_page <= last_printed_page:
            return False
        candidates.append(
            _TocCandidate(
                title=f"{marker} {title}",
                match_title=title,
                printed_page=printed_page,
                range_start_printed_page=(
                    pending_range_start
                    if pending_range_start is not None and pending_range_start < printed_page
                    else None
                ),
            )
        )
        expected_number += 1
        last_printed_page = printed_page
        pending_marker = ""
        pending_parts = []
        pending_range_start = None
        return True

    for raw_line in lines:
        line = _normalize_line(raw_line)
        trailing_match = re.search(r"(\d{1,3})$", line)
        if trailing_match:
            all_pages.append(int(trailing_match.group(1)))

        full_match = re.match(
            r"^(?:\u9605\u8bfb\s+)?(\d{1,2}\*?)\s+(.+?)\s+(\d{1,3})$",
            line,
        )
        if full_match and int(full_match.group(1).rstrip("*")) == expected_number:
            marker, body, printed_page = full_match.groups()
            if pending_marker and not pending_parts:
                pending_range_start = int(pending_marker.rstrip("*"))
            add_candidate(marker, [body], int(printed_page))
            continue

        standalone_match = re.fullmatch(r"(\d{1,3}\*?)", line)
        if pending_marker:
            if standalone_match:
                value = int(standalone_match.group(1).rstrip("*"))
                if value > last_printed_page and value != expected_number:
                    add_candidate(pending_marker, pending_parts, value)
                    continue
            if trailing_match:
                printed_page = int(trailing_match.group(1))
                prefix = line[: trailing_match.start()].strip()
                if prefix and not prefix.startswith("/"):
                    pending_parts.append(prefix)
                if printed_page > last_printed_page:
                    add_candidate(pending_marker, pending_parts, printed_page)
                    continue
            pending_parts.append(line)
            continue

        if standalone_match:
            marker = standalone_match.group(1)
            if int(marker.rstrip("*")) == expected_number:
                pending_marker = marker
                pending_parts = []
            elif int(marker.rstrip("*")) > last_printed_page:
                pending_range_start = int(marker.rstrip("*"))

    return _parsed_toc(candidates, all_pages)


def _parse_english_toc_pages(pages: list[Any]) -> _ParsedToc:
    candidates: list[_TocCandidate] = []
    all_pages: list[int] = []
    for page in pages:
        fragments = _extract_text_fragments(page)
        page_candidates, page_numbers = _parse_english_toc_fragments(
            fragments,
            float(page.mediabox.width),
        )
        candidates.extend(page_candidates)
        all_pages.extend(page_numbers)
    candidates.sort(key=lambda item: item.printed_page)
    deduped: list[_TocCandidate] = []
    seen_pages: set[int] = set()
    for candidate in candidates:
        if candidate.printed_page in seen_pages:
            continue
        seen_pages.add(candidate.printed_page)
        deduped.append(candidate)
    return _parsed_toc(deduped, all_pages)


def _parse_english_toc_fragments(
    fragments: list[_TextFragment],
    page_width: float,
) -> tuple[list[_TocCandidate], list[int]]:
    number_rows = sorted(
        [
            fragment
            for fragment in fragments
            if re.fullmatch(r"\d{1,2}", fragment.text)
            and 0 < fragment.x < page_width * 0.13
            and fragment.y > 0
        ],
        key=lambda item: item.y,
        reverse=True,
    )
    page_refs = [
        (fragment, int(match.group(1)))
        for fragment in fragments
        if (match := re.fullmatch(r"p\.?\s*(\d{1,3})", fragment.text.casefold()))
        and 0 < fragment.x < page_width * 0.35
        and fragment.y > 0
    ]
    divider_y = max(
        (fragment.y for fragment in fragments if fragment.text.casefold().startswith("unit section a")),
        default=None,
    )
    has_bridging = any(fragment.text.casefold() == "bridging unit" for fragment in fragments)

    candidates: list[_TocCandidate] = []
    for index, number_row in enumerate(number_rows):
        lower_y = number_rows[index + 1].y if index + 1 < len(number_rows) else 0
        title_parts = sorted(
            [
                fragment
                for fragment in fragments
                if page_width * 0.11 < fragment.x < page_width * 0.3
                and number_row.y - 20.5 <= fragment.y <= number_row.y + 5
            ],
            key=lambda item: item.y,
            reverse=True,
        )
        matching_refs = [
            (fragment, page_number)
            for fragment, page_number in page_refs
            if lower_y < fragment.y < number_row.y + 5
        ]
        if not title_parts or not matching_refs:
            continue
        page_fragment, printed_page = max(matching_refs, key=lambda item: item[0].y)
        del page_fragment
        title = " ".join(fragment.text for fragment in title_parts).strip()
        if not title:
            continue
        number = int(number_row.text)
        kind = "Bridging" if has_bridging and divider_y is not None and number_row.y > divider_y else "Unit"
        candidates.append(
            _TocCandidate(
                title=f"{kind} {number}: {title}",
                match_title=title,
                printed_page=printed_page,
            )
        )
    return candidates, [page_number for _, page_number in page_refs]


def _extract_text_fragments(page: Any) -> list[_TextFragment]:
    fragments: list[_TextFragment] = []

    def visit(text: str, _cm: Any, tm: Any, _font: Any, _size: Any) -> None:
        normalized = " ".join(text.split())
        if normalized:
            fragments.append(
                _TextFragment(
                    text=normalized,
                    x=float(tm[4]),
                    y=float(tm[5]),
                )
            )

    try:
        page.extract_text(visitor_text=visit)
    except Exception:
        return []
    return fragments


def _parsed_toc(candidates: list[_TocCandidate], all_pages: list[int]) -> _ParsedToc:
    terminal_page = None
    if candidates:
        later_pages = [page for page in all_pages if page > candidates[-1].printed_page]
        if later_pages:
            terminal_page = min(later_pages)
    return _ParsedToc(candidates=candidates, terminal_printed_page=terminal_page)


def _parse_generic_toc_lines(lines: list[str]) -> _ParsedToc:
    candidates: list[_TocCandidate] = []
    last_page = 0
    entry_pattern = re.compile(
        r"^\s*((?:第[一二三四五六七八九十百0-9]+(?:节|课)|[0-9]+[.、])\s*.+?)\s*[.·…\-— ]{0,}\s*(\d{1,3})\s*$"
    )
    for raw_line in lines:
        line = " ".join(raw_line.split())
        match = entry_pattern.match(line)
        if not match:
            continue
        title = match.group(1).strip(" .·…-—")
        printed_page = int(match.group(2))
        if printed_page <= last_page or len(title) < 3:
            continue
        match_title = re.sub(r"^(?:第[一二三四五六七八九十百0-9]+(?:节|课)|[0-9]+[.、])\s*", "", title).strip()
        candidates.append(_TocCandidate(title=title, match_title=match_title, printed_page=printed_page))
        last_page = printed_page
    return _ParsedToc(candidates=candidates, terminal_printed_page=None)


def parse_model_toc_response(response_text: str, page_count: int) -> list[tuple[str, int]]:
    try:
        payload = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise ValueError("Model TOC is not valid JSON") from exc
    raw_entries = payload.get("entries") if isinstance(payload, dict) else None
    if not isinstance(raw_entries, list) or len(raw_entries) < 2:
        raise ValueError("Model TOC needs at least two entries")
    entries: list[tuple[str, int]] = []
    previous_page = 0
    seen_titles: set[str] = set()
    for raw_entry in raw_entries[:120]:
        if not isinstance(raw_entry, dict):
            raise ValueError("Model TOC entry must be an object")
        title = " ".join(str(raw_entry.get("title", "")).split())[:160]
        try:
            physical_page = int(raw_entry.get("physical_page", 0))
        except (TypeError, ValueError) as exc:
            raise ValueError("Model TOC page is invalid") from exc
        normalized_title = _normalize_for_match(title)
        if len(normalized_title) < 2 or normalized_title in seen_titles:
            raise ValueError("Model TOC title is invalid or duplicated")
        if physical_page <= previous_page or physical_page < 1 or physical_page > page_count:
            raise ValueError("Model TOC pages must be unique, monotonic, and in range")
        entries.append((title, physical_page))
        previous_page = physical_page
        seen_titles.add(normalized_title)
    return entries


def apply_model_toc_entries(
    manifest: TextbookManifest,
    entries: list[tuple[str, int]],
    *,
    output_root: Path = LESSON_OUTPUT_DIR,
) -> TextbookManifest:
    source = Path(manifest.source_pdf_path)
    reader = PdfReader(str(source))
    if len(entries) < 2:
        raise ValueError("Validated model TOC needs at least two entries")
    for title, physical_page in entries:
        if physical_page < 1 or physical_page > len(reader.pages):
            raise ValueError("Validated model TOC page is out of range")
        page_text = _normalize_for_match(_extract_page_text(reader.pages[physical_page - 1]))
        title_text = _normalize_for_match(title)
        if title_text not in page_text:
            raise ValueError("Validated model TOC title is not supported by the target page")

    output_dir = output_root / _safe_component(manifest.upload_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    lessons: list[LessonPdf] = []
    for index, (title, physical_page) in enumerate(entries):
        next_page = entries[index + 1][1] if index + 1 < len(entries) else len(reader.pages) + 1
        lesson_id = f"lesson-{index + 1:03d}"
        target = output_dir / f"{lesson_id}-{_safe_slug(title) or lesson_id}.pdf"
        _write_page_range(reader, target, physical_page - 1, next_page - 2)
        lessons.append(
            LessonPdf(
                lesson_id=lesson_id,
                title=title,
                page_start=physical_page,
                page_end=next_page - 1,
                pdf_path=str(target),
                status="ready",
            )
        )
    resolved = replace(
        manifest,
        output_dir=str(output_dir),
        status="ready",
        lessons=lessons,
        split_method="model_toc",
    )
    return _write_manifest(validate_textbook_manifest(resolved), output_root)


def validate_textbook_manifest(manifest: TextbookManifest) -> TextbookManifest:
    """Validate that lesson ranges conserve source pages and match written outputs."""

    source = Path(manifest.source_pdf_path)
    try:
        reader = PdfReader(str(source))
    except Exception as exc:
        raise ValidationError("Source PDF could not be reopened for split validation") from exc
    source_page_count = len(reader.pages)
    page_use_count: Counter[int] = Counter()
    out_of_range: set[int] = set()
    expected_output_page_count = 0
    actual_output_page_count = 0
    output_mismatches: list[str] = []
    covered_ranges: list[tuple[int, int]] = []

    for lesson in manifest.lessons:
        covered_ranges.append((lesson.page_start, lesson.page_end))
        expected_count = max(0, lesson.page_end - lesson.page_start + 1)
        expected_output_page_count += expected_count
        if lesson.page_start < 1 or lesson.page_end < lesson.page_start:
            out_of_range.update(range(min(lesson.page_start, lesson.page_end), max(lesson.page_start, lesson.page_end) + 1))
        for page_number in range(lesson.page_start, lesson.page_end + 1):
            if 1 <= page_number <= source_page_count:
                page_use_count[page_number] += 1
            else:
                out_of_range.add(page_number)
        try:
            actual_count = len(PdfReader(lesson.pdf_path).pages)
        except Exception:
            actual_count = 0
            output_mismatches.append(f"{lesson.lesson_id}: output PDF is unreadable")
        else:
            if actual_count != expected_count:
                output_mismatches.append(
                    f"{lesson.lesson_id}: expected {expected_count} pages, found {actual_count}"
                )
        actual_output_page_count += actual_count

    covered_pages = sorted(page_use_count)
    duplicate_pages = tuple(page for page, count in sorted(page_use_count.items()) if count > 1)
    uncovered_numbers = [page for page in range(1, source_page_count + 1) if page not in page_use_count]
    internal_gap_pages: tuple[int, ...] = ()
    if covered_pages:
        first_covered = covered_pages[0]
        last_covered = covered_pages[-1]
        internal_gap_pages = tuple(
            page for page in uncovered_numbers if first_covered < page < last_covered
        )
        leading_uncovered = tuple(page for page in uncovered_numbers if page < first_covered)
        trailing_uncovered = tuple(page for page in uncovered_numbers if page > last_covered)
    else:
        leading_uncovered = tuple(uncovered_numbers)
        trailing_uncovered = ()

    classifications = tuple(
        _classify_uncovered_page(page_number, reader.pages[page_number - 1])
        for page_number in uncovered_numbers
    )
    has_unassigned_instruction = any(
        item.category in {"teaching", "unknown"} for item in classifications
    )
    if out_of_range or duplicate_pages or output_mismatches:
        status = "split_failed"
    elif has_unassigned_instruction:
        status = "needs_page_review"
    else:
        status = "ready"

    report = SplitValidationReport(
        validator_version=SPLIT_VALIDATION_VERSION,
        source_fingerprint=_source_fingerprint(source),
        source_page_count=source_page_count,
        covered_ranges=tuple(covered_ranges),
        covered_page_count=len(covered_pages),
        expected_output_page_count=expected_output_page_count,
        actual_output_page_count=actual_output_page_count,
        internal_gap_pages=internal_gap_pages,
        duplicate_pages=duplicate_pages,
        out_of_range_pages=tuple(sorted(out_of_range)),
        output_page_mismatches=tuple(output_mismatches),
        leading_uncovered_pages=leading_uncovered,
        trailing_uncovered_pages=trailing_uncovered,
        uncovered_pages=classifications,
        validated_at=_now(),
    )
    return replace(manifest, status=status, split_validation=report)


def _classify_uncovered_page(page_number: int, page: Any) -> UncoveredPageClassification:
    text = " ".join(_extract_page_text(page).split())
    normalized = _normalize_for_match(text)
    if not normalized:
        return UncoveredPageClassification(page_number, "administrative", "blank_page", 1.0)

    administrative_markers = (
        "cover",
        "backcover",
        "封面",
        "封底",
        "copyright",
        "版权",
        "图书在版",
        "cip",
        "isbn",
        "contents",
        "目录",
        "出版说明",
    )
    teaching_markers = (
        "exercise",
        "practice",
        "review",
        "vocabulary",
        "grammar",
        "experiment",
        "练习",
        "习题",
        "复习",
        "回顾",
        "语文园地",
        "词汇",
        "课外诵读",
        "综合实践",
        "写作",
    )
    if any(_normalize_for_match(marker) in normalized for marker in teaching_markers):
        return UncoveredPageClassification(page_number, "teaching", "teaching_marker", 0.95)
    if len(normalized) <= 1200 and any(
        _normalize_for_match(marker) in normalized for marker in administrative_markers
    ):
        return UncoveredPageClassification(page_number, "administrative", "administrative_marker", 0.95)
    return UncoveredPageClassification(page_number, "unknown", "insufficient_local_evidence", 0.0)


def _source_fingerprint(source: Path) -> str:
    digest = hashlib.sha256()
    with source.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_split_validation(raw: Any) -> SplitValidationReport | None:
    if not isinstance(raw, dict):
        return None
    classifications = tuple(
        UncoveredPageClassification(**item)
        for item in raw.get("uncovered_pages", [])
        if isinstance(item, dict)
    )
    return SplitValidationReport(
        validator_version=str(raw.get("validator_version", "legacy")),
        source_fingerprint=str(raw.get("source_fingerprint", "")),
        source_page_count=int(raw.get("source_page_count", 0)),
        covered_ranges=tuple(tuple(item) for item in raw.get("covered_ranges", [])),
        covered_page_count=int(raw.get("covered_page_count", 0)),
        expected_output_page_count=int(raw.get("expected_output_page_count", 0)),
        actual_output_page_count=int(raw.get("actual_output_page_count", 0)),
        internal_gap_pages=tuple(raw.get("internal_gap_pages", [])),
        duplicate_pages=tuple(raw.get("duplicate_pages", [])),
        out_of_range_pages=tuple(raw.get("out_of_range_pages", [])),
        output_page_mismatches=tuple(raw.get("output_page_mismatches", [])),
        leading_uncovered_pages=tuple(raw.get("leading_uncovered_pages", [])),
        trailing_uncovered_pages=tuple(raw.get("trailing_uncovered_pages", [])),
        uncovered_pages=classifications,
        validated_at=str(raw.get("validated_at", "")),
    )


def _infer_printed_page_offset(
    reader: PdfReader,
    candidates: list[_TocCandidate],
    toc_end_page_index: int,
) -> int | None:
    matches: Counter[int] = Counter()
    page_text_cache: dict[int, str] = {}
    for candidate in candidates[:8]:
        normalized_title = _normalize_for_match(candidate.match_title)
        if not _is_matchable_title(normalized_title):
            continue
        minimum_offset = max(0, toc_end_page_index + 2 - candidate.printed_page)
        maximum_offset = min(MAX_PRINTED_PAGE_OFFSET, len(reader.pages) - candidate.printed_page)
        for offset in range(minimum_offset, maximum_offset + 1):
            page_index = candidate.printed_page + offset - 1
            if page_index not in page_text_cache:
                page_text_cache[page_index] = _normalize_for_match(
                    _extract_page_text(reader.pages[page_index])
                )
            if normalized_title in page_text_cache[page_index]:
                matches[offset] += 1
                break

    if not matches:
        return None
    ranked = matches.most_common()
    best_offset, best_count = ranked[0]
    if best_count < 2:
        return None
    if len(ranked) > 1 and ranked[1][1] == best_count:
        return None
    return best_offset


def _include_math_chapter_intros(
    entries: list[tuple[str, int]],
    outline_entries: list[tuple[str, int]],
) -> list[tuple[str, int]]:
    chapter_outlines = [
        (title, page_index)
        for title, page_index in outline_entries
        if re.match(
            r"^\u7b2c[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\u767e\d]+\u7ae0",
            title,
        )
    ]
    first_entry_indexes: list[int] = []
    seen_chapters: set[str] = set()
    for index, (title, _page_index) in enumerate(entries):
        chapter = title.split(" - ", 1)[0]
        if chapter in seen_chapters:
            continue
        seen_chapters.add(chapter)
        first_entry_indexes.append(index)
    if len(chapter_outlines) != len(first_entry_indexes):
        return entries

    adjusted = list(entries)
    for (_outline_title, outline_start), entry_index in zip(chapter_outlines, first_entry_indexes):
        title, lesson_start = adjusted[entry_index]
        if not 0 <= lesson_start - outline_start <= 2:
            return entries
        adjusted[entry_index] = (title, outline_start)
    return adjusted


def _clean_outline_title(title: str) -> str:
    had_pdf_suffix = bool(re.search(r"\.pdf$", title, flags=re.IGNORECASE))
    cleaned = re.sub(r"\.pdf$", "", title, flags=re.IGNORECASE).strip()
    normalized = _normalize_for_match(cleaned)
    if normalized in {
        "\u76ee\u5f55",
        "contents",
        "\u5c01\u9762",
        "\u7248\u6743",
        "\u524d\u8a00",
        "cover",
        "foreword",
    }:
        return ""
    if had_pdf_suffix and re.fullmatch(r"[a-z]{2,8}", cleaned.casefold()):
        return ""
    return cleaned


def _clean_chinese_lesson_title(parts: list[str]) -> str:
    joined = " ".join(part.strip() for part in parts if part.strip())
    title = joined.split("/", 1)[0].strip()
    title = re.sub(r"^\u9605\u8bfb\s+", "", title)
    return title


def _normalize_line(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    return re.sub(r"\s+", " ", normalized).strip()


def _normalize_for_match(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return "".join(character for character in normalized if character.isalnum())


def _is_matchable_title(value: str) -> bool:
    contains_cjk = any("\u4e00" <= character <= "\u9fff" for character in value)
    return len(value) >= (2 if contains_cjk else 4)


def _extract_page_text(page: Any) -> str:
    try:
        return page.extract_text() or ""
    except Exception:
        return ""


def _write_page_range(reader: PdfReader, target: Path, start_page: int, end_page: int) -> None:
    writer = PdfWriter()
    for page_index in range(start_page, end_page + 1):
        writer.add_page(reader.pages[page_index])
    with target.open("wb") as handle:
        writer.write(handle)


def _write_manifest(manifest: TextbookManifest, output_root: Path) -> TextbookManifest:
    output_dir = output_root / _safe_component(manifest.upload_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                **asdict(manifest),
                "lessons": [asdict(lesson) for lesson in manifest.lessons],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return manifest


def _metadata_manifest_fields(metadata: Any) -> dict[str, Any]:
    return {
        "grade_level": metadata.grade_level,
        "school_stage": metadata.school_stage,
        "publisher": metadata.publisher,
        "edition": metadata.edition,
        "volume": metadata.volume,
        "general_teaching_mode": metadata.general_teaching_mode,
        "metadata_confidence": metadata.confidence,
        "metadata_status": metadata.status,
        "metadata_evidence": metadata.evidence,
    }


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-").lower()
    return slug[:48]


def _safe_component(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._") or "unknown"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
