"""Local subject detection for uploaded learning files."""

from __future__ import annotations

from pathlib import Path

import re
import json

from app.core.models import Subject, TextbookMetadata


SUBJECT_KEYWORDS: dict[Subject, tuple[str, ...]] = {
    Subject.MATH: (
        "math",
        "mathematics",
        "algebra",
        "geometry",
        "calculus",
        "数学",
        "代数",
        "几何",
        "函数",
    ),
    Subject.CHINESE: ("chinese", "语文", "阅读", "作文", "文言文", "古诗"),
    Subject.ENGLISH: ("english", "英语", "英语阅读", "grammar", "reading", "vocabulary", "完形", "听力"),
    Subject.PHYSICS: ("physics", "物理", "力学", "电学", "光学"),
    Subject.CHEMISTRY: ("chemistry", "化学", "元素", "化合物"),
    Subject.BIOLOGY: ("biology", "生物学", "生物", "细胞", "遗传"),
    Subject.HISTORY: ("history", "历史", "中国史", "世界史"),
    Subject.GEOGRAPHY: ("geography", "地理", "地图", "气候", "区域"),
    Subject.POLITICS: ("politics", "思想政治", "道德与法治", "政治", "法治"),
    Subject.SCIENCE: ("science", "科学"),
}

_PUBLISHERS = {
    "人民教育出版社": ("人民教育出版社", "人教版", "pep"),
    "北京师范大学出版社": ("北京师范大学出版社", "北师大版"),
    "山东教育出版社": ("山东教育出版社", "鲁教版"),
    "江苏凤凰教育出版社": ("江苏凤凰教育出版社", "苏教版"),
}

_GENERAL_MODE_KEYWORDS = {
    "skill_operation": ("操作", "技能", "程序设计", "编程", "信息科技", "劳动技术"),
    "artistic_creation": ("音乐", "美术", "艺术", "创作", "绘画", "设计作品"),
    "physical_practice": ("体育", "动作", "体能", "运动", "训练"),
    "project_inquiry": ("项目", "探究", "实验", "调查", "综合实践"),
}
_SCHOOL_STAGES = {"primary", "junior_high", "senior_high", "unknown"}
_GENERAL_MODES = {
    "",
    "knowledge_understanding",
    "skill_operation",
    "artistic_creation",
    "physical_practice",
    "project_inquiry",
}


def detect_subject_from_text(text: str) -> Subject:
    lowered = text.lower()
    scores: dict[Subject, int] = {}
    for subject, keywords in SUBJECT_KEYWORDS.items():
        scores[subject] = sum(len(keyword) for keyword in keywords if keyword.lower() in lowered)
    best_subject = max(scores, key=scores.get)
    return best_subject if scores[best_subject] > 0 else Subject.OTHER


def detect_subject_from_upload(filename: str, sample_text: str = "") -> Subject:
    path = Path(filename)
    filename_subject = detect_subject_from_text(path.stem)
    return filename_subject if filename_subject is not Subject.OTHER else detect_subject_from_text(sample_text)


def detect_textbook_metadata(filename: str, sample_text: str = "") -> TextbookMetadata:
    combined = f"{Path(filename).stem} {sample_text}".strip()
    lowered = combined.lower()
    subject = detect_subject_from_upload(filename, sample_text)
    evidence: list[str] = []

    grade_level = "unknown"
    grade_match = re.search(r"(?:第?)([一二三四五六七八九]|1[0-2]|[1-9])年级", combined)
    if grade_match:
        chinese_numbers = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9"}
        grade_level = chinese_numbers.get(grade_match.group(1), grade_match.group(1))
        evidence.append(f"grade:{grade_match.group(0)}")
    else:
        english_grade = re.search(r"\bgrade\s*(1[0-2]|[1-9])\b", lowered)
        if english_grade:
            grade_level = english_grade.group(1)
            evidence.append(f"grade:{english_grade.group(0)}")
        stage_grade = re.search(r"(高[一二三]|初[一二三])", combined)
        if stage_grade:
            stage_map = {"初一": "7", "初二": "8", "初三": "9", "高一": "10", "高二": "11", "高三": "12"}
            grade_level = stage_map[stage_grade.group(1)]
            evidence.append(f"grade:{stage_grade.group(0)}")

    if grade_level != "unknown":
        grade_number = int(grade_level)
        school_stage = "primary" if grade_number <= 6 else "junior_high" if grade_number <= 9 else "senior_high"
    elif "小学" in combined:
        school_stage = "primary"
        evidence.append("stage:小学")
    elif "初中" in combined:
        school_stage = "junior_high"
        evidence.append("stage:初中")
    elif "高中" in combined:
        school_stage = "senior_high"
        evidence.append("stage:高中")
    else:
        school_stage = "unknown"

    publisher = ""
    edition = ""
    for publisher_name, aliases in _PUBLISHERS.items():
        matched = next((alias for alias in aliases if alias.lower() in lowered), None)
        if matched:
            publisher = publisher_name
            edition = next((alias for alias in aliases if alias.endswith("版")), "")
            evidence.append(f"publisher:{matched}")
            break

    volume = next((value for value in ("上册", "下册", "全一册") if value in combined), "")
    if not volume:
        if "first volume" in lowered:
            volume = "first"
        elif "second volume" in lowered:
            volume = "second"
    if volume:
        evidence.append(f"volume:{volume}")
    if subject is not Subject.OTHER:
        evidence.append(f"subject:{subject.value}")

    general_mode = ""
    if subject is Subject.OTHER:
        general_mode = "knowledge_understanding"
        for mode, keywords in _GENERAL_MODE_KEYWORDS.items():
            if any(keyword.lower() in lowered for keyword in keywords):
                general_mode = mode
                break

    core_evidence = int(subject is not Subject.OTHER) + int(school_stage != "unknown")
    confidence = min(0.98, 0.45 + 0.2 * core_evidence + 0.05 * bool(publisher) + 0.05 * bool(volume))
    status = "confirmed" if school_stage != "unknown" and (subject is not Subject.OTHER or general_mode) else "waiting_model"
    if subject is Subject.OTHER and school_stage == "unknown":
        confidence = min(confidence, 0.45)

    return TextbookMetadata(
        subject=subject,
        grade_level=grade_level,
        school_stage=school_stage,
        publisher=publisher,
        edition=edition,
        volume=volume,
        general_teaching_mode=general_mode,
        confidence=confidence,
        status=status,
        evidence=tuple(evidence),
    )


def parse_model_metadata_response(response_text: str) -> TextbookMetadata:
    try:
        payload = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise ValueError("Model metadata is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("Model metadata must be a JSON object")
    try:
        subject = Subject(str(payload.get("subject", "other")).strip().casefold())
    except ValueError:
        subject = Subject.OTHER
    if subject is Subject.SCIENCE:
        subject = Subject.OTHER
    grade_level = str(payload.get("grade_level", "unknown")).strip().casefold()
    if grade_level not in {str(value) for value in range(1, 13)} | {"unknown"}:
        raise ValueError("Model grade_level is invalid")
    school_stage = str(payload.get("school_stage", "unknown")).strip().casefold()
    if school_stage not in _SCHOOL_STAGES:
        raise ValueError("Model school_stage is invalid")
    if grade_level != "unknown":
        grade_number = int(grade_level)
        expected_stage = "primary" if grade_number <= 6 else "junior_high" if grade_number <= 9 else "senior_high"
        if school_stage != expected_stage:
            raise ValueError("Model grade and school stage are inconsistent")
    confidence = float(payload.get("confidence", 0))
    if not 0 <= confidence <= 1:
        raise ValueError("Model metadata confidence is invalid")
    general_mode = str(payload.get("general_teaching_mode", "")).strip().casefold()
    if general_mode not in _GENERAL_MODES:
        raise ValueError("Model general teaching mode is invalid")
    if subject is Subject.OTHER and not general_mode:
        general_mode = "knowledge_understanding"
    evidence_value = payload.get("evidence", [])
    if not isinstance(evidence_value, list):
        raise ValueError("Model metadata evidence must be a list")
    evidence = tuple(str(item).strip()[:240] for item in evidence_value[:12] if str(item).strip())
    status = "confirmed" if confidence >= 0.75 and school_stage != "unknown" and evidence else "waiting_model"
    return TextbookMetadata(
        subject=subject,
        grade_level=grade_level,
        school_stage=school_stage,
        publisher=str(payload.get("publisher", "")).strip()[:160],
        edition=str(payload.get("edition", "")).strip()[:80],
        volume=str(payload.get("volume", "")).strip()[:40],
        general_teaching_mode=general_mode,
        confidence=confidence,
        status=status,
        evidence=evidence,
    )
