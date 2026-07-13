"""Exam extraction, automatic textbook mapping, and score-based weighting."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Callable

from app.adapters.local_ocr import ExtractedDocumentPage, extract_document_pages
from app.adapters.openai_llm import OpenAIResponsesClient
from app.config import AppConfig, get_openai_api_key
from app.errors import ProviderError
from app.repositories.learning_repository import LearningRepository


CALCULATION_VERSION = "section-score-recency-v1"
QUESTION_PATTERN = re.compile(r"(?m)^\s*(\d{1,3})\s*[\.、．]\s*")
SCORE_PATTERN = re.compile(r"(?:(?:本题|每题)\s*)?[（(]?\s*(\d+(?:\.\d+)?)\s*分\s*[）)]?")
TOTAL_SCORE_PATTERN = re.compile(r"(?:满分|总分)\s*[：:]?\s*(\d+(?:\.\d+)?)\s*分")
EXAM_YEAR_PATTERN = re.compile(r"(?<!\d)((?:19|20)\d{2})(?:\s*年)?(?!\d)")
EXAM_NAME_MARKERS = ("考试", "试卷", "测试", "中考", "高考", "月考", "期中", "期末")


@dataclass(frozen=True)
class ExamMetadata:
    exam_name: str
    exam_year: int | None
    name_status: str
    name_evidence: str
    year_status: str
    year_evidence: str


def detect_exam_metadata(
    filename: str,
    page_texts: list[str],
    *,
    current_year: int | None = None,
) -> ExamMetadata:
    """Extract an evidence-backed exam name and actual year without inferring missing values."""

    maximum_year = current_year or date.today().year
    filename_stem = Path(filename).stem
    cleaned_stem = re.sub(r"^[0-9a-f]{8,}[-_]", "", filename_stem, flags=re.IGNORECASE)
    cleaned_stem = EXAM_YEAR_PATTERN.sub("", cleaned_stem)
    cleaned_stem = re.sub(r"^[\s._-]+|[\s._-]+$", "", cleaned_stem)
    generic_names = {"", "scan", "scanned", "document", "paper", "试卷", "扫描件"}
    exam_name = cleaned_stem
    name_evidence = f"filename:{filename_stem}" if cleaned_stem.casefold() not in generic_names else ""
    name_status = "detected" if name_evidence else "unknown"

    for page_number, page_text in enumerate(page_texts[:3], start=1):
        for raw_line in page_text.splitlines()[:30]:
            line = " ".join(raw_line.split()).strip(" -_·")
            if 4 <= len(line) <= 120 and any(marker in line for marker in EXAM_NAME_MARKERS):
                without_year = EXAM_YEAR_PATTERN.sub("", line).strip(" -_·")
                if len(without_year) >= 4:
                    exam_name = without_year
                    name_status = "detected"
                    name_evidence = f"page:{page_number}:{line[:160]}"
                    break
        if name_status == "detected" and name_evidence.startswith("page:"):
            break

    exam_year: int | None = None
    year_evidence = ""
    year_sources = [("filename", filename_stem)] + [
        (f"page:{index}", text[:4000]) for index, text in enumerate(page_texts[:3], start=1)
    ]
    for source_label, source_text in year_sources:
        for match in EXAM_YEAR_PATTERN.finditer(source_text):
            candidate = int(match.group(1))
            if 1980 <= candidate <= maximum_year:
                exam_year = candidate
                year_evidence = f"{source_label}:{match.group(0)}"
                break
        if exam_year is not None:
            break
    return ExamMetadata(
        exam_name=exam_name or filename_stem or "未命名试卷",
        exam_year=exam_year,
        name_status=name_status,
        name_evidence=name_evidence,
        year_status="detected" if exam_year is not None else "unknown",
        year_evidence=year_evidence,
    )


def analyze_exam(
    exam_paper_id: str,
    repository: LearningRepository,
    config: AppConfig,
    progress: Callable[[str, int, str | None], None],
) -> str:
    paper = repository.get_exam_paper(exam_paper_id)
    if paper is None:
        raise ValueError("Exam paper not found")
    repository.update_exam_status(exam_paper_id, "extracting")
    progress("extracting", 8, None)
    pages = extract_document_pages(
        Path(paper["source_path"]),
        Path(config.processed_data_dir) / "exam_pages" / exam_paper_id,
    )
    metadata = detect_exam_metadata(
        Path(str(paper["source_path"])).name,
        [page.text for page in pages],
    )
    repository.update_exam_metadata(
        exam_paper_id,
        exam_name=metadata.exam_name,
        exam_year=metadata.exam_year,
        name_status=metadata.name_status,
        name_evidence=metadata.name_evidence,
        year_status=metadata.year_status,
        year_evidence=metadata.year_evidence,
    )
    total_score = _find_total_score(pages)
    questions: list[dict[str, Any]] = []
    for page in pages:
        repository.upsert_exam_page(exam_paper_id, _page_payload(page))
        questions.extend(split_page_questions(page))
    invalid_score_total = _invalidate_impossible_scores(questions, total_score)
    progress("extracting", 42, None)
    question_ids: list[tuple[str, dict[str, Any]]] = []
    for question in questions:
        question_ids.append((repository.upsert_exam_question(exam_paper_id, question), question))
    sections = repository.list_sections(str(paper["textbook_id"]))
    if not sections:
        repository.update_exam_status(exam_paper_id, "failed", total_score)
        progress("failed", 100, "missing_textbook_sections")
        return "failed"

    repository.update_exam_status(exam_paper_id, "mapping", total_score)
    progress("mapping", 48, None)
    waiting_model = False
    unresolved = invalid_score_total
    waiting_error: str | None = None
    for index, (question_id, question) in enumerate(question_ids, start=1):
        mapping = map_question(question, sections, config)
        repository.upsert_exam_mapping(question_id, mapping)
        waiting_model = waiting_model or mapping["status"] == "waiting_model"
        if mapping["status"] == "waiting_model" and not waiting_error:
            waiting_error = mapping.get("safe_error_status")
        unresolved += int(mapping["status"] != "validated_auto")
        progress("mapping", 48 + round(index / max(1, len(question_ids)) * 42), mapping.get("safe_error_status"))

    if waiting_model:
        status = "waiting_model"
    elif unresolved:
        status = "partial"
    else:
        status = "complete"
    repository.update_exam_status(exam_paper_id, status, total_score)
    compute_textbook_weights(str(paper["textbook_id"]), repository)
    progress(status, 100, waiting_error)
    return status


def split_page_questions(page: ExtractedDocumentPage) -> list[dict[str, Any]]:
    text = page.text.strip()
    if not text:
        return []
    matches = list(QUESTION_PATTERN.finditer(text))
    if not matches:
        return [_question_payload(f"p{page.page_number}", page.page_number, text, page.confidence, page.image_path)]
    questions: list[dict[str, Any]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start() : end].strip()
        questions.append(_question_payload(match.group(1), page.page_number, block, page.confidence, page.image_path))
    return questions


def map_question(question: dict[str, Any], sections: list[dict[str, Any]], config: AppConfig) -> dict[str, Any]:
    if config.llm_provider != "openai" or not config.openai_api_key_configured:
        return {"section_id": None, "model_name": config.llm_model, "confidence": 0, "evidence_text": "", "status": "waiting_model", "safe_error_status": "missing_api_key"}
    candidates = [
        {
            "section_id": row["section_id"],
            "title": row["title"],
            "pages": [row["page_start"], row["page_end"]],
            "excerpt": str(row.get("content_excerpt", ""))[:1200],
        }
        for row in sections
    ]
    instructions = (
        "Map one exam question to exactly one supplied textbook section. Use only the candidate sections. "
        "Return JSON only with section_id, confidence from 0 to 1, and evidence_text. "
        "If no unique section is supported, return section_id null and confidence 0. Do not invent a section."
    )
    input_text = json.dumps(
        {"question": question["question_text"], "score_points": question.get("score_points"), "candidate_sections": candidates},
        ensure_ascii=False,
    )
    try:
        client = OpenAIResponsesClient(
            api_key=get_openai_api_key() or "",
            base_url=config.openai_base_url,
            timeout_seconds=config.timeout_seconds,
        )
        response = client.generate_structured_with_image(
            model=config.llm_model,
            instructions=instructions,
            input_text=input_text,
            image_path=question.get("image_path"),
        )
        payload = _parse_json_object(response.text)
    except ProviderError as exc:
        return {"section_id": None, "model_name": config.llm_model, "confidence": 0, "evidence_text": "", "status": "waiting_model", "safe_error_status": exc.status}
    except (ValueError, TypeError, json.JSONDecodeError):
        return {"section_id": None, "model_name": config.llm_model, "confidence": 0, "evidence_text": "", "status": "unrecognized", "safe_error_status": "invalid_mapping"}

    section_ids = {str(row["section_id"]) for row in sections}
    section_id = payload.get("section_id")
    confidence = _bounded_float(payload.get("confidence"))
    evidence = str(payload.get("evidence_text") or "").strip()
    valid = isinstance(section_id, str) and section_id in section_ids and confidence >= 0.6 and bool(evidence)
    return {
        "section_id": section_id if valid else None,
        "model_name": response.model,
        "confidence": confidence,
        "evidence_text": evidence,
        "status": "validated_auto" if valid else "unrecognized",
    }


def compute_textbook_weights(textbook_id: str, repository: LearningRepository) -> list[dict[str, Any]]:
    evidence_rows = repository.weight_evidence_rows(textbook_id)
    by_section: dict[str, list[dict[str, Any]]] = defaultdict(list)
    score_by_section: dict[str, float] = defaultdict(float)
    current_year = date.today().year
    for row in evidence_rows:
        age = max(current_year - int(row["exam_year"]), 0)
        weighted = float(row["score_points"]) * (0.5 ** (age / 3.0))
        score_by_section[str(row["section_id"])] += weighted
        by_section[str(row["section_id"])].append(
            {
                "exam_paper_id": row["exam_paper_id"],
                "exam_name": row["exam_name"],
                "question_id": row["question_id"],
                "question_index": row["question_index"],
                "page_number": row["page_number"],
                "score_points": row["score_points"],
                "score_evidence": row["score_evidence"],
            }
        )
    max_score = max(score_by_section.values(), default=0)
    rows: list[dict[str, Any]] = []
    for section_id, raw_score in score_by_section.items():
        normalized = raw_score / max_score if max_score else 0
        rows.append(
            {
                "section_id": section_id,
                "raw_score": round(raw_score, 6),
                "normalized_weight": round(normalized, 6),
                "star_level": _star_level(normalized),
                "evidence": by_section[section_id],
            }
        )
    rows.sort(key=lambda item: (-item["star_level"], -item["normalized_weight"], item["section_id"]))
    batch_id = repository.append_weight_snapshot(textbook_id, rows, CALCULATION_VERSION)
    for row in rows:
        row["batch_id"] = batch_id
    return rows


def _page_payload(page: ExtractedDocumentPage) -> dict[str, Any]:
    return {"page_number": page.page_number, "text": page.text, "method": page.method, "confidence": page.confidence, "image_path": page.image_path}


def _question_payload(question_index: str, page_number: int, text: str, confidence: float, image_path: str) -> dict[str, Any]:
    score_match = _explicit_question_score(text[:500])
    return {
        "question_index": question_index,
        "page_number": page_number,
        "question_text": text[:8000],
        "score_points": float(score_match.group(1)) if score_match else None,
        "score_evidence": score_match.group(0) if score_match else None,
        "confidence": confidence,
        "image_path": image_path,
        "status": "extracted" if text else "unrecognized",
    }


def _find_total_score(pages: list[ExtractedDocumentPage]) -> float | None:
    for page in pages:
        match = TOTAL_SCORE_PATTERN.search(page.text[:2000])
        if match:
            return float(match.group(1))
    return None


def _explicit_question_score(text: str) -> re.Match[str] | None:
    for match in SCORE_PATTERN.finditer(text):
        prefix = text[max(0, match.start() - 6) : match.start()]
        if "满分" in prefix or "总分" in prefix:
            continue
        return match
    return None


def _invalidate_impossible_scores(questions: list[dict[str, Any]], total_score: float | None) -> int:
    if total_score is None:
        return 0
    known_total = sum(float(row["score_points"]) for row in questions if row.get("score_points") is not None)
    if known_total <= total_score:
        return 0
    invalid_count = 0
    for row in questions:
        if row.get("score_points") is None:
            continue
        row["score_points"] = None
        row["score_evidence"] = None
        row["status"] = "invalid_score_total"
        invalid_count += 1
    return invalid_count


def _parse_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
    payload = json.loads(cleaned)
    if not isinstance(payload, dict):
        raise ValueError("Mapping response must be an object")
    return payload


def _bounded_float(value: Any) -> float:
    try:
        return max(0.0, min(float(value), 1.0))
    except (TypeError, ValueError):
        return 0.0


def _star_level(normalized: float) -> int:
    if normalized >= 0.8:
        return 5
    if normalized >= 0.6:
        return 4
    if normalized >= 0.35:
        return 3
    if normalized >= 0.15:
        return 2
    return 1
