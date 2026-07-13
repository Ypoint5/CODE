"""Local upload storage for textbooks, exam papers, and wrong-question photos."""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.core.models import Subject
from app.core.subject_detection import detect_subject_from_text, detect_subject_from_upload
from app.errors import ValidationError


TEXTBOOK_UPLOAD_DIR = Path("data/uploads/textbooks")
EXAM_PAPER_UPLOAD_DIR = Path("data/uploads/exam_papers")
WRONG_PHOTO_UPLOAD_DIR = Path("data/uploads/wrong_photos")
UPLOAD_REGISTRY = Path("data/uploads/upload_registry.jsonl")


@dataclass(frozen=True)
class StoredUpload:
    upload_id: str
    original_filename: str
    stored_path: str
    upload_type: str
    subject: Subject
    uploaded_at: str
    note: str = ""


def safe_filename(filename: str) -> str:
    path = Path(filename).name
    suffix = Path(path).suffix
    stem = Path(path).stem
    cleaned_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    cleaned_suffix = re.sub(r"[^A-Za-z0-9.]+", "", suffix)
    if not cleaned_stem:
        cleaned_stem = "upload"
    return f"{cleaned_stem}{cleaned_suffix or '.bin'}"


def _next_upload_id(upload_type: str) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return f"{upload_type}-{timestamp}"


def _read_sample_text(path: Path, max_chars: int = 4096) -> str:
    if path.suffix.lower() not in {".txt", ".md", ".csv"}:
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")[:max_chars]
    except OSError:
        return ""


def _store_file(source_path: Path, target_dir: Path, upload_type: str, note: str = "") -> StoredUpload:
    if not source_path.exists() or not source_path.is_file():
        raise ValidationError(f"Upload source does not exist: {source_path}")

    target_dir.mkdir(parents=True, exist_ok=True)
    UPLOAD_REGISTRY.parent.mkdir(parents=True, exist_ok=True)

    upload_id = _next_upload_id(upload_type)
    filename = safe_filename(source_path.name)
    stored_path = target_dir / f"{upload_id}-{filename}"
    shutil.copyfile(source_path, stored_path)

    subject = detect_subject_from_upload(source_path.name, _read_sample_text(stored_path))
    record = StoredUpload(
        upload_id=upload_id,
        original_filename=source_path.name,
        stored_path=str(stored_path),
        upload_type=upload_type,
        subject=subject,
        uploaded_at=datetime.now(timezone.utc).isoformat(),
        note=note,
    )
    append_upload_record(record)
    return record


def _store_bytes(filename: str, content: bytes, target_dir: Path, upload_type: str, note: str = "") -> StoredUpload:
    if not filename:
        raise ValidationError("Upload filename is required")
    if not content:
        raise ValidationError("Upload content is empty")

    target_dir.mkdir(parents=True, exist_ok=True)
    UPLOAD_REGISTRY.parent.mkdir(parents=True, exist_ok=True)

    upload_id = _next_upload_id(upload_type)
    safe_name = safe_filename(filename)
    stored_path = target_dir / f"{upload_id}-{safe_name}"
    stored_path.write_bytes(content)

    sample_text = ""
    if stored_path.suffix.lower() in {".txt", ".md", ".csv"}:
        sample_text = content[:4096].decode("utf-8", errors="ignore")
    subject = detect_subject_from_text(f"{Path(filename).stem} {sample_text}")

    record = StoredUpload(
        upload_id=upload_id,
        original_filename=filename,
        stored_path=str(stored_path),
        upload_type=upload_type,
        subject=subject,
        uploaded_at=datetime.now(timezone.utc).isoformat(),
        note=note,
    )
    append_upload_record(record)
    return record


def store_textbook_upload(source_path: Path, note: str = "") -> StoredUpload:
    return _store_file(source_path, TEXTBOOK_UPLOAD_DIR, "textbook", note)


def store_exam_paper_upload(source_path: Path, note: str = "") -> StoredUpload:
    return _store_file(source_path, EXAM_PAPER_UPLOAD_DIR, "exam_paper", note)


def store_wrong_photo_upload(source_path: Path, note: str = "") -> StoredUpload:
    return _store_file(source_path, WRONG_PHOTO_UPLOAD_DIR, "wrong_photo", note)


def store_textbook_upload_bytes(filename: str, content: bytes, note: str = "") -> StoredUpload:
    return _store_bytes(filename, content, TEXTBOOK_UPLOAD_DIR, "textbook", note)


def store_exam_paper_upload_bytes(filename: str, content: bytes, note: str = "") -> StoredUpload:
    return _store_bytes(filename, content, EXAM_PAPER_UPLOAD_DIR, "exam_paper", note)


def store_wrong_photo_upload_bytes(filename: str, content: bytes, note: str = "") -> StoredUpload:
    return _store_bytes(filename, content, WRONG_PHOTO_UPLOAD_DIR, "wrong_photo", note)


def append_upload_record(record: StoredUpload) -> None:
    with UPLOAD_REGISTRY.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "upload_id": record.upload_id,
                    "original_filename": record.original_filename,
                    "stored_path": record.stored_path,
                    "upload_type": record.upload_type,
                    "subject": record.subject.value,
                    "uploaded_at": record.uploaded_at,
                    "note": record.note,
                },
                ensure_ascii=False,
            )
            + "\n"
        )


def list_recent_uploads(limit: int = 8) -> list[dict[str, str]]:
    if not UPLOAD_REGISTRY.exists():
        return []
    rows: list[dict[str, str]] = []
    with UPLOAD_REGISTRY.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows[-limit:][::-1]
