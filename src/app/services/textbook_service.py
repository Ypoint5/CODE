"""Incremental textbook manifest ingestion into the canonical database."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from app.adapters.pdf_text import extract_pdf_text
from app.adapters.textbook_splitter import TextbookManifest, apply_model_toc_entries, parse_model_toc_response
from app.config import AppConfig
from app.core.subject_detection import parse_model_metadata_response
from app.errors import ProviderError
from app.repositories.learning_repository import LearningRepository
from app.services.llm_provider import build_text_client


def sync_textbook_manifests(repository: LearningRepository, manifests: list[TextbookManifest]) -> None:
    for manifest in manifests:
        if repository.textbook_exists(manifest.upload_id):
            repository.update_textbook_manifest_state(
                textbook_id=manifest.upload_id,
                title=manifest.original_filename,
                subject=manifest.subject,
                source_path=manifest.source_pdf_path,
                content_hash=_file_hash(Path(manifest.source_pdf_path)),
                status=manifest.status,
            )
            _upsert_manifest_metadata(repository, manifest)
            _upsert_manifest_validation(repository, manifest)
            continue
        source_path = Path(manifest.source_pdf_path)
        source_hash = _file_hash(source_path)
        sections: list[dict[str, object]] = []
        for index, lesson in enumerate(manifest.lessons, start=1):
            lesson_path = Path(lesson.pdf_path)
            excerpt = ""
            if lesson_path.exists():
                try:
                    excerpt = extract_pdf_text(lesson_path, max_chars=4000, focus_page=1).text
                except Exception:
                    excerpt = ""
            sections.append(
                {
                    "section_id": f"{manifest.upload_id}:{lesson.lesson_id}",
                    "lesson_id": lesson.lesson_id,
                    "title": lesson.title,
                    "page_start": lesson.page_start,
                    "page_end": lesson.page_end,
                    "display_order": index,
                    "pdf_path": str(lesson_path),
                    "content_excerpt": excerpt,
                    "content_hash": _file_hash(lesson_path),
                }
            )
        repository.upsert_textbook(
            textbook_id=manifest.upload_id,
            title=manifest.original_filename,
            subject=manifest.subject,
            source_path=str(source_path),
            content_hash=source_hash,
            status=manifest.status,
            uploaded_at=manifest.created_at,
            sections=sections,
        )
        _upsert_manifest_metadata(repository, manifest)
        _upsert_manifest_validation(repository, manifest)


def _upsert_manifest_metadata(repository: LearningRepository, manifest: TextbookManifest) -> None:
    repository.upsert_textbook_metadata(
        textbook_id=manifest.upload_id,
        subject=manifest.subject,
        grade_level=manifest.grade_level,
        school_stage=manifest.school_stage,
        publisher=manifest.publisher,
        edition=manifest.edition,
        volume=manifest.volume,
        general_teaching_mode=manifest.general_teaching_mode,
        confidence=manifest.metadata_confidence,
        status=manifest.metadata_status,
        evidence=list(manifest.metadata_evidence),
    )


def _upsert_manifest_validation(repository: LearningRepository, manifest: TextbookManifest) -> None:
    report = manifest.split_validation
    if report is None:
        return
    repository.upsert_textbook_split_validation(
        textbook_id=manifest.upload_id,
        validator_version=report.validator_version,
        source_fingerprint=report.source_fingerprint,
        status=manifest.status,
        report=asdict(report),
        validated_at=report.validated_at,
    )


def _file_hash(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return "not_available"
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_textbook_manifest_metadata(
    manifest: TextbookManifest,
    config: AppConfig,
    *,
    client_factory: Any = None,
) -> TextbookManifest:
    if manifest.metadata_status == "confirmed":
        return manifest
    if config.llm_provider == "none":
        return manifest
    try:
        excerpt = extract_pdf_text(
            Path(manifest.source_pdf_path),
            max_chars=min(config.llm_context_char_limit, 6000),
            focus_page=1,
        ).text
        client = client_factory() if client_factory is not None else build_text_client(config)
        response = client.generate_text(
            model=config.llm_model,
            instructions=(
                "Classify one Chinese K-12 textbook from its filename and extracted cover/contents text. "
                "Return JSON only with subject, grade_level, school_stage, publisher, edition, volume, "
                "general_teaching_mode, confidence, and evidence. Subject must be one of math, chinese, "
                "english, history, geography, politics, physics, chemistry, biology, or other. "
                "School stage must be primary, junior_high, senior_high, or unknown. Never guess missing evidence."
            ),
            input_text=f"Filename: {manifest.original_filename}\nExtracted text:\n{excerpt}",
        )
        metadata = parse_model_metadata_response(response.text)
    except (ProviderError, ValueError, OSError):
        return manifest
    return replace(
        manifest,
        subject=metadata.subject.value,
        grade_level=metadata.grade_level,
        school_stage=metadata.school_stage,
        publisher=metadata.publisher,
        edition=metadata.edition,
        volume=metadata.volume,
        general_teaching_mode=metadata.general_teaching_mode,
        metadata_confidence=metadata.confidence,
        metadata_status=metadata.status,
        metadata_evidence=metadata.evidence,
    )


def resolve_textbook_manifest_structure(
    manifest: TextbookManifest,
    config: AppConfig,
    *,
    client_factory: Any = None,
) -> TextbookManifest:
    if manifest.split_method != "full_book_fallback":
        return manifest
    if config.llm_provider == "none":
        return replace(manifest, status="waiting_model")
    try:
        reader = PdfReader(manifest.source_pdf_path)
        page_blocks: list[str] = []
        for index, page in enumerate(reader.pages[:16], start=1):
            text_value = (page.extract_text() or "").strip()
            if text_value:
                page_blocks.append(f"[physical_page={index}]\n{text_value[:1800]}")
        if not page_blocks:
            return replace(manifest, status="waiting_model")
        client = client_factory() if client_factory is not None else build_text_client(config)
        response = client.generate_text(
            model=config.llm_model,
            instructions=(
                "Read only the supplied physical-page-marked textbook contents text. Return JSON only as "
                '{"entries":[{"title":"...","physical_page":1}]}. Use physical PDF page numbers, '
                "at least two entries, strict increasing order, and titles that appear verbatim on their start pages. "
                "Do not invent a table of contents when evidence is insufficient."
            ),
            input_text="\n\n".join(page_blocks),
        )
        entries = parse_model_toc_response(response.text, len(reader.pages))
        return apply_model_toc_entries(
            manifest,
            entries,
            output_root=Path(manifest.output_dir).parent,
        )
    except (ProviderError, ValueError, OSError):
        return replace(manifest, status="waiting_model")
