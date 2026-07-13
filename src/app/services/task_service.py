"""Bounded background processing for OCR and model work."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import RLock

from app.config import AppConfig
from app.repositories.learning_repository import LearningRepository
from app.services.exam_service import analyze_exam
from app.adapters.local_ocr import extract_document_pages
from app.services.exam_service import map_question
from app.services.mistake_service import record_photo_mistake
from pathlib import Path


_EXECUTOR: ThreadPoolExecutor | None = None
_LOCK = RLock()
_ACTIVE_ENTITIES: set[str] = set()


def submit_exam_job(exam_paper_id: str, config: AppConfig, *, force: bool = False) -> str:
    repository = LearningRepository(config.db_path)
    latest = repository.find_latest_job("exam_analysis", exam_paper_id)
    if latest and latest["status"] in {"queued", "extracting", "mapping"} and not force:
        return str(latest["job_id"])
    job_id = repository.create_job("exam_analysis", exam_paper_id)
    _executor(config.max_workers).submit(_run_exam_job, job_id, exam_paper_id, config)
    return job_id


def recover_background_jobs(config: AppConfig) -> None:
    repository = LearningRepository(config.db_path)
    for job in repository.list_recoverable_jobs():
        entity_id = str(job["entity_id"])
        if entity_id in _ACTIVE_ENTITIES:
            continue
        if job["job_kind"] == "exam_analysis":
            _executor(config.max_workers).submit(_run_exam_job, str(job["job_id"]), entity_id, config)
        elif job["job_kind"] == "wrong_photo":
            _executor(config.max_workers).submit(_run_wrong_photo_job, str(job["job_id"]), entity_id, config)


def submit_wrong_photo_job(upload_id: str, config: AppConfig, *, force: bool = False) -> str:
    repository = LearningRepository(config.db_path)
    latest = repository.find_latest_job("wrong_photo", upload_id)
    if latest and latest["status"] in {"queued", "extracting", "mapping"} and not force:
        return str(latest["job_id"])
    job_id = repository.create_job("wrong_photo", upload_id)
    _executor(config.max_workers).submit(_run_wrong_photo_job, job_id, upload_id, config)
    return job_id


def _run_exam_job(job_id: str, exam_paper_id: str, config: AppConfig) -> None:
    with _LOCK:
        if exam_paper_id in _ACTIVE_ENTITIES:
            return
        _ACTIVE_ENTITIES.add(exam_paper_id)
    repository = LearningRepository(config.db_path)

    def progress(status: str, percent: int, safe_error_status: str | None) -> None:
        repository.update_job(job_id, status=status, progress=percent, safe_error_status=safe_error_status)

    try:
        analyze_exam(exam_paper_id, repository, config, progress)
    except Exception:
        repository.update_exam_status(exam_paper_id, "failed")
        progress("failed", 100, "processing_failed")
    finally:
        with _LOCK:
            _ACTIVE_ENTITIES.discard(exam_paper_id)


def _run_wrong_photo_job(job_id: str, upload_id: str, config: AppConfig) -> None:
    repository = LearningRepository(config.db_path)
    source = repository.get_wrong_photo_source(upload_id)
    if source is None:
        repository.update_job(job_id, status="failed", progress=100, safe_error_status="missing_photo_source")
        return
    try:
        repository.update_wrong_photo_source(upload_id, "extracting")
        repository.update_job(job_id, status="extracting", progress=20)
        pages = extract_document_pages(
            Path(source["source_path"]),
            Path(config.processed_data_dir) / "wrong_photo_ocr" / upload_id,
        )
        question_text = "\n".join(page.text for page in pages if page.text).strip()
        section_id = None
        safe_error = None
        if source.get("textbook_id") and question_text:
            sections = repository.list_sections(str(source["textbook_id"]))
            if sections:
                repository.update_job(job_id, status="mapping", progress=65)
                mapping = map_question(
                    {"question_text": question_text, "score_points": None, "image_path": pages[0].image_path if pages else None},
                    sections,
                    config,
                )
                section_id = mapping.get("section_id")
                safe_error = mapping.get("safe_error_status")
        mistake_id = record_photo_mistake(
            upload_id=upload_id,
            subject=str(source["subject"]),
            occurred_at=str(source["occurred_at"]),
            question_text=question_text or "Photo question could not be recognized",
            textbook_id=source.get("textbook_id"),
            section_id=section_id,
            db_path=config.db_path,
        )
        status = "complete" if question_text and (not source.get("textbook_id") or section_id) else "partial"
        if safe_error in {"quota_limited", "rate_limited", "missing_api_key"}:
            status = "waiting_model"
        repository.update_wrong_photo_source(upload_id, status, mistake_id)
        repository.update_job(job_id, status=status, progress=100, safe_error_status=safe_error)
    except Exception:
        repository.update_wrong_photo_source(upload_id, "failed")
        repository.update_job(job_id, status="failed", progress=100, safe_error_status="processing_failed")


def _executor(max_workers: int) -> ThreadPoolExecutor:
    global _EXECUTOR
    with _LOCK:
        if _EXECUTOR is None:
            _EXECUTOR = ThreadPoolExecutor(max_workers=max(1, min(max_workers, 4)), thread_name_prefix="stu-job")
        return _EXECUTOR
