from pathlib import Path

import fitz
from pypdf import PdfReader, PdfWriter

from app.adapters.local_uploads import StoredUpload
from app.adapters.textbook_splitter import (
    LessonPdf,
    TextbookManifest,
    _TextFragment,
    _TocCandidate,
    _infer_printed_page_offset,
    _parse_chinese_toc_lines,
    _parse_english_toc_fragments,
    _parse_generic_toc_lines,
    _parse_math_toc_lines,
    parse_model_toc_response,
    apply_model_toc_entries,
    split_textbook_pdf,
    validate_textbook_manifest,
)
from app.core.models import Subject


def _write_sample_pdf(path: Path, with_outline: bool) -> None:
    writer = PdfWriter()
    for _ in range(4):
        writer.add_blank_page(width=200, height=200)
    if with_outline:
        writer.add_outline_item("Lesson One", 0)
        writer.add_outline_item("Lesson Two", 2)
    with path.open("wb") as handle:
        writer.write(handle)


def _upload_record(path: Path) -> StoredUpload:
    return StoredUpload(
        upload_id="textbook-test",
        original_filename=path.name,
        stored_path=str(path),
        upload_type="textbook",
        subject=Subject.MATH,
        uploaded_at="2026-07-06T00:00:00+00:00",
    )


def test_split_textbook_pdf_uses_outline_ranges(tmp_path) -> None:
    source = tmp_path / "Grade 7 Math first volume.pdf"
    _write_sample_pdf(source, with_outline=True)

    manifest = split_textbook_pdf(_upload_record(source), output_root=tmp_path / "lessons")

    assert manifest.status == "ready"
    assert manifest.split_method == "outline"
    assert [lesson.title for lesson in manifest.lessons] == ["Lesson One", "Lesson Two"]
    assert [(lesson.page_start, lesson.page_end) for lesson in manifest.lessons] == [(1, 2), (3, 4)]
    assert PdfReader(manifest.lessons[0].pdf_path).get_num_pages() == 2
    assert PdfReader(manifest.lessons[1].pdf_path).get_num_pages() == 2
    assert manifest.grade_level == "7"
    assert manifest.school_stage == "junior_high"
    assert manifest.metadata_status == "confirmed"
    assert manifest.split_validation is not None
    assert manifest.split_validation.source_page_count == 4
    assert manifest.split_validation.uncovered_pages == ()


def test_split_textbook_pdf_without_outline_marks_manual_toc(tmp_path) -> None:
    source = tmp_path / "math-no-outline.pdf"
    _write_sample_pdf(source, with_outline=False)

    manifest = split_textbook_pdf(_upload_record(source), output_root=tmp_path / "lessons")

    assert manifest.status == "needs_manual_toc"
    assert manifest.split_method == "full_book_fallback"
    assert len(manifest.lessons) == 1
    assert manifest.lessons[0].status == "needs_review"
    assert Path(manifest.lessons[0].pdf_path).exists()


def test_math_printed_toc_parser_extracts_numbered_lessons() -> None:
    parsed = _parse_math_toc_lines(
        [
            "\u7b2c\u4e00\u7ae0 \u4e30\u5bcc\u7684\u56fe\u5f62\u4e16\u754c",
            "1 \u751f\u6d3b\u4e2d\u7684\u7acb\u4f53\u56fe\u5f62 \u2026\u2026\u2026\u2026 2",
            "2 \u4ece\u7acb\u4f53\u56fe\u5f62\u5230\u5e73\u9762\u56fe\u5f62 \u2026\u2026\u2026\u2026 9",
            "\u95ee\u9898\u89e3\u51b3\u7b56\u7565:\u5206\u7c7b\u8ba8\u8bba \u2026\u2026\u2026\u2026 22",
            "\u56de\u987e\u4e0e\u601d\u8003 \u2026\u2026\u2026\u2026 23",
        ]
    )

    assert [(item.match_title, item.printed_page) for item in parsed.candidates] == [
        ("\u751f\u6d3b\u4e2d\u7684\u7acb\u4f53\u56fe\u5f62", 2),
        ("\u4ece\u7acb\u4f53\u56fe\u5f62\u5230\u5e73\u9762\u56fe\u5f62", 9),
    ]
    assert parsed.terminal_printed_page == 22


def test_chinese_printed_toc_parser_reassembles_fragmented_entries() -> None:
    parsed = _parse_chinese_toc_lines(
        [
            "1",
            "\u9605\u8bfb 1 \u8349\u539f / \u8001\u820d 2",
            "2",
            "\u4e01\u9999\u7ed3",
            "/ \u5b97\u749e 7",
            "3 \u8bd7\u8bcd\u4e09\u9996 11",
            "\u5199\u4f5c \u70ed\u7231\u751f\u6d3b,\u70ed\u7231\u5199\u4f5c 14",
            "21",
            "\u9605\u8bfb 4 \u4e03\u5f8b\u00b7\u957f\u5f81 / \u6bdb\u6cfd\u4e1c 22",
        ]
    )

    assert [(item.title, item.printed_page) for item in parsed.candidates] == [
        ("1 \u8349\u539f", 2),
        ("2 \u4e01\u9999\u7ed3", 7),
        ("3 \u8bd7\u8bcd\u4e09\u9996", 11),
        ("4 \u4e03\u5f8b\u00b7\u957f\u5f81", 22),
    ]
    assert parsed.candidates[0].range_start_printed_page == 1
    assert parsed.candidates[3].range_start_printed_page == 21
    assert parsed.terminal_printed_page is None


def test_english_toc_fragment_parser_pairs_titles_and_pages() -> None:
    fragments = [
        _TextFragment("Bridging Unit", 71, 650),
        _TextFragment("Unit Section A", 100, 400),
        _TextFragment("1", 57, 600),
        _TextFragment("Hello!", 81, 600),
        _TextFragment("p.1", 155, 550),
        _TextFragment("2", 57, 500),
        _TextFragment("Keep Tidy!", 81, 500),
        _TextFragment("p.9", 155, 450),
        _TextFragment("1", 57, 350),
        _TextFragment("You and Me", 81, 350),
        _TextFragment("p.25", 155, 300),
    ]

    candidates, page_numbers = _parse_english_toc_fragments(fragments, page_width=600)

    assert [(item.title, item.printed_page) for item in candidates] == [
        ("Bridging 1: Hello!", 1),
        ("Bridging 2: Keep Tidy!", 9),
        ("Unit 1: You and Me", 25),
    ]
    assert page_numbers == [1, 9, 25]


class _FakeTextPage:
    def __init__(self, text: str) -> None:
        self.text = text

    def extract_text(self) -> str:
        return self.text


class _FakeReader:
    def __init__(self, page_texts: list[str]) -> None:
        self.pages = [_FakeTextPage(text) for text in page_texts]


def test_printed_page_offset_requires_repeated_title_evidence() -> None:
    reader = _FakeReader(
        [
            "cover",
            "contents",
            "front matter",
            "\u8349\u539f appears in a unit preview",
            "first lesson",
            "transition",
            "\u4e01\u9999\u7ed3",
            "transition",
            "\u8bd7\u8bcd\u4e09\u9996",
        ]
    )
    candidates = [
        _TocCandidate("1 \u8349\u539f", "\u8349\u539f", 2),
        _TocCandidate("2 \u4e01\u9999\u7ed3", "\u4e01\u9999\u7ed3", 4),
        _TocCandidate("3 \u8bd7\u8bcd\u4e09\u9996", "\u8bd7\u8bcd\u4e09\u9996", 6),
    ]

    assert _infer_printed_page_offset(reader, candidates, toc_end_page_index=1) == 3


def test_generic_toc_parser_supports_new_subjects_without_fabricating_ranges() -> None:
    parsed = _parse_generic_toc_lines(
        [
            "第一章 机械运动 1",
            "第一节 长度和时间的测量 2",
            "第二节 运动的描述 8",
            "第二章 声现象 21",
        ]
    )

    assert [(item.title, item.printed_page) for item in parsed.candidates] == [
        ("第一节 长度和时间的测量", 2),
        ("第二节 运动的描述", 8),
    ]


def test_model_toc_response_requires_monotonic_validated_physical_pages() -> None:
    entries = parse_model_toc_response(
        '{"entries":[{"title":"机械运动","physical_page":5},'
        '{"title":"声音的特性","physical_page":18}]}',
        page_count=40,
    )
    assert entries == [("机械运动", 5), ("声音的特性", 18)]

    for invalid in (
        '{"entries":[{"title":"A","physical_page":5}]}',
        '{"entries":[{"title":"机械运动","physical_page":18},{"title":"声音","physical_page":5}]}',
        '{"entries":[{"title":"机械运动","physical_page":0},{"title":"声音","physical_page":5}]}',
    ):
        try:
            parse_model_toc_response(invalid, page_count=40)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid model TOC must be rejected")


def test_validated_model_toc_creates_lesson_ranges_without_deleting_source(tmp_path) -> None:
    source = tmp_path / "physics.pdf"
    document = fitz.open()
    for text_value in ("Cover", "Contents", "Mechanical motion", "Practice", "Sound features", "Review"):
        page = document.new_page()
        page.insert_text((40, 60), text_value)
    document.save(source)
    document.close()
    manifest = split_textbook_pdf(_upload_record(source), output_root=tmp_path / "lessons")

    resolved = apply_model_toc_entries(
        manifest,
        [("Mechanical motion", 3), ("Sound features", 5)],
        output_root=tmp_path / "lessons",
    )

    assert source.exists()
    assert resolved.status == "ready"
    assert resolved.split_method == "model_toc"
    assert [(lesson.page_start, lesson.page_end) for lesson in resolved.lessons] == [(3, 4), (5, 6)]
    assert resolved.split_validation is not None
    assert [item.category for item in resolved.split_validation.uncovered_pages] == [
        "administrative",
        "administrative",
    ]


def _write_text_pdf(path: Path, page_texts: list[str]) -> None:
    document = fitz.open()
    for page_text in page_texts:
        page = document.new_page()
        if page_text:
            page.insert_text((40, 60), page_text)
    document.save(path)
    document.close()


def _write_range(source: Path, target: Path, start_page: int, end_page: int) -> None:
    reader = PdfReader(source)
    writer = PdfWriter()
    for page_number in range(start_page, end_page + 1):
        writer.add_page(reader.pages[page_number - 1])
    with target.open("wb") as handle:
        writer.write(handle)


def _validation_manifest(source: Path, lessons: list[LessonPdf]) -> TextbookManifest:
    return TextbookManifest(
        upload_id="validation-test",
        original_filename=source.name,
        subject="math",
        source_pdf_path=str(source),
        output_dir=str(source.parent),
        status="ready",
        created_at="2026-07-13T00:00:00+00:00",
        lessons=lessons,
        split_method="test",
    )


def test_split_validation_blocks_uncovered_teaching_pages(tmp_path) -> None:
    source = tmp_path / "source.pdf"
    lesson_path = tmp_path / "lesson.pdf"
    _write_text_pdf(source, ["Cover", "Lesson 1", "Lesson 1 practice", "Review exercises", "Vocabulary"])
    _write_range(source, lesson_path, 2, 3)
    manifest = _validation_manifest(
        source,
        [LessonPdf("lesson-001", "Lesson 1", 2, 3, str(lesson_path), "ready")],
    )

    validated = validate_textbook_manifest(manifest)

    assert validated.status == "needs_page_review"
    assert validated.split_validation is not None
    assert validated.split_validation.trailing_uncovered_pages == (4, 5)
    assert [item.category for item in validated.split_validation.uncovered_pages] == [
        "administrative",
        "teaching",
        "teaching",
    ]


def test_split_validation_reports_internal_gap_and_duplicate_page(tmp_path) -> None:
    source = tmp_path / "source.pdf"
    first_path = tmp_path / "first.pdf"
    second_path = tmp_path / "second.pdf"
    _write_text_pdf(source, ["Cover", "Lesson A", "Practice", "Lesson B", "Back cover"])
    _write_range(source, first_path, 2, 2)
    _write_range(source, second_path, 2, 4)
    manifest = _validation_manifest(
        source,
        [
            LessonPdf("lesson-001", "Lesson A", 2, 2, str(first_path), "ready"),
            LessonPdf("lesson-002", "Lesson B", 2, 4, str(second_path), "ready"),
        ],
    )

    validated = validate_textbook_manifest(manifest)

    assert validated.status == "split_failed"
    assert validated.split_validation is not None
    assert validated.split_validation.duplicate_pages == (2,)


def test_split_validation_reopens_outputs_and_rejects_page_count_mismatch(tmp_path) -> None:
    source = tmp_path / "source.pdf"
    lesson_path = tmp_path / "lesson.pdf"
    _write_text_pdf(source, ["Lesson 1", "Practice"])
    _write_range(source, lesson_path, 1, 1)
    manifest = _validation_manifest(
        source,
        [LessonPdf("lesson-001", "Lesson 1", 1, 2, str(lesson_path), "ready")],
    )

    validated = validate_textbook_manifest(manifest)

    assert validated.status == "split_failed"
    assert validated.split_validation is not None
    assert validated.split_validation.output_page_mismatches == (
        "lesson-001: expected 2 pages, found 1",
    )
