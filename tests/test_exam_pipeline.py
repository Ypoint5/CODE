from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from app.adapters.local_ocr import ExtractedDocumentPage
from app.config import load_config
from app.repositories.learning_repository import LearningRepository
from app.services.exam_service import (
    _find_total_score,
    _invalidate_impossible_scores,
    compute_textbook_weights,
    detect_exam_metadata,
    map_question,
    split_page_questions,
)
from app.services import exam_service


def _seed_exam(repository: LearningRepository, tmp_path: Path, *, exam_id: str, year: int) -> tuple[str, str]:
    book = tmp_path / "book.pdf"
    book.write_bytes(b"book")
    paper = tmp_path / f"{exam_id}.pdf"
    paper.write_bytes(exam_id.encode("ascii"))
    repository.upsert_textbook(
        textbook_id="book-1",
        title="Math",
        subject="math",
        source_path=str(book),
        content_hash="book",
        status="ready",
        uploaded_at="2026-01-01T00:00:00+00:00",
        sections=[
            {
                "section_id": "section-1",
                "lesson_id": "lesson-1",
                "title": "Section 1",
                "page_start": 1,
                "page_end": 2,
                "display_order": 1,
                "pdf_path": str(book),
            }
        ],
    )
    repository.create_exam_paper(
        exam_paper_id=exam_id,
        textbook_id="book-1",
        exam_name=exam_id,
        subject="math",
        exam_year=year,
        region="Local",
        source_path=str(paper),
    )
    question_id = repository.upsert_exam_question(
        exam_id,
        {
            "question_index": "1",
            "page_number": 1,
            "question_text": "1. Solve (10 points)",
            "score_points": 10,
            "score_evidence": "10 points",
            "confidence": 1,
        },
    )
    repository.upsert_exam_mapping(
        question_id,
        {
            "section_id": "section-1",
            "model_name": "test",
            "confidence": 0.9,
            "evidence_text": "linear equation",
            "status": "validated_auto",
        },
    )
    return exam_id, question_id


def test_question_split_keeps_explicit_scores_and_not_total_score() -> None:
    page = ExtractedDocumentPage(
        page_number=1,
        text="满分：100分\n1. 第一题（5分）\n2. 第二题",
        method="text",
        confidence=1,
        image_path="page.png",
    )

    rows = split_page_questions(page)

    assert len(rows) == 2
    assert rows[0]["score_points"] == 5
    assert rows[1]["score_points"] is None


def test_impossible_known_score_total_is_excluded() -> None:
    rows = [
        {"score_points": 60, "score_evidence": "60 points", "status": "extracted"},
        {"score_points": 60, "score_evidence": "60 points", "status": "extracted"},
    ]

    invalid_count = _invalidate_impossible_scores(rows, 100)

    assert invalid_count == 2
    assert all(row["score_points"] is None for row in rows)
    assert all(row["status"] == "invalid_score_total" for row in rows)


def test_missing_model_configuration_keeps_mapping_waiting(tmp_path: Path) -> None:
    repository = LearningRepository(str(tmp_path / "db.sqlite3"))
    _seed_exam(repository, tmp_path, exam_id="paper-1", year=2026)
    config = replace(load_config(), openai_api_key_configured=False)

    result = map_question(
        {"question_text": "Solve x + 1 = 2", "score_points": 5, "image_path": None},
        repository.list_sections("book-1"),
        config,
    )

    assert result["status"] == "waiting_model"
    assert result["section_id"] is None


def test_unknown_scores_do_not_enter_weights_and_recency_decay_is_reproducible(tmp_path: Path, monkeypatch) -> None:
    repository = LearningRepository(str(tmp_path / "db.sqlite3"))
    _seed_exam(repository, tmp_path, exam_id="new", year=2026)
    _seed_exam(repository, tmp_path, exam_id="old", year=2023)
    unknown_id = repository.upsert_exam_question(
        "new",
        {"question_index": "2", "page_number": 2, "question_text": "No score", "score_points": None, "confidence": 1},
    )
    repository.upsert_exam_mapping(
        unknown_id,
        {"section_id": "section-1", "model_name": "test", "confidence": 0.9, "evidence_text": "match", "status": "validated_auto"},
    )

    rows = compute_textbook_weights("book-1", repository)

    assert len(rows) == 1
    assert rows[0]["raw_score"] == 15.0
    assert len(rows[0]["evidence"]) == 2
    assert rows[0]["star_level"] == 5


def test_total_score_requires_explicit_total_label() -> None:
    pages = [ExtractedDocumentPage(1, "这道题有100分这个数字，但没有总分标签", "text", 1, "page.png")]
    assert _find_total_score(pages) is None


def test_exam_metadata_uses_filename_and_page_evidence_without_guessing() -> None:
    detected = detect_exam_metadata(
        "2024年七年级数学期末考试.pdf",
        ["七年级数学期末考试\n满分：100分"],
        current_year=2026,
    )
    unknown = detect_exam_metadata("scan.pdf", ["数学练习题\n满分：100分"], current_year=2026)

    assert detected.exam_name == "七年级数学期末考试"
    assert detected.exam_year == 2024
    assert detected.name_status == "detected"
    assert detected.year_status == "detected"
    assert detected.year_evidence
    assert unknown.exam_year is None
    assert unknown.year_status == "unknown"


def test_unknown_year_exam_is_excluded_until_year_is_confirmed(tmp_path: Path) -> None:
    repository = LearningRepository(str(tmp_path / "db.sqlite3"))
    _seed_exam(repository, tmp_path, exam_id="known", year=2026)
    _seed_exam(repository, tmp_path, exam_id="unknown", year=None)

    rows = compute_textbook_weights("book-1", repository)

    assert rows[0]["raw_score"] == 10.0
    assert {item["exam_paper_id"] for item in rows[0]["evidence"]} == {"known"}
    first_batch = rows[0]["batch_id"]
    repeated = compute_textbook_weights("book-1", repository)
    latest = repository.latest_weights("book-1")
    assert repeated[0]["batch_id"] == first_batch
    assert latest[0]["batch_id"] == first_batch


def test_exam_analysis_preserves_ocr_results_when_model_is_unavailable(tmp_path: Path, monkeypatch) -> None:
    repository = LearningRepository(str(tmp_path / "db.sqlite3"))
    exam_id, _ = _seed_exam(repository, tmp_path, exam_id="paper-waiting", year=2026)
    monkeypatch.setattr(
        exam_service,
        "extract_document_pages",
        lambda *_args, **_kwargs: [
            ExtractedDocumentPage(1, "满分：10分\n1. 计算一加一。（5分）\n2. 说明理由。（5分）", "rapidocr", 0.95, "page.png")
        ],
    )
    config = replace(load_config(), openai_api_key_configured=False)
    progress_rows: list[tuple[str, int, str | None]] = []

    status = exam_service.analyze_exam(
        exam_id,
        repository,
        config,
        lambda state, percent, error: progress_rows.append((state, percent, error)),
    )

    questions = repository.list_exam_questions(exam_id)
    assert status == "waiting_model"
    assert len(questions) == 2
    assert all(row["score_points"] == 5 for row in questions)
    assert all(row["mapping_status"] == "waiting_model" for row in questions)
    assert progress_rows[-1] == ("waiting_model", 100, "missing_api_key")
