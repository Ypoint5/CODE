"""Validated reading-task selection and content-only transcript matching."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any


READING_MATCHER_VERSION = "content-sequence-v1"
READING_SCRIPT_VERSION = "lesson-body-v1"
READING_MODES = {"listen_follow", "independent", "role_reading", "recitation"}


@dataclass(frozen=True)
class ReadingTask:
    page_number: int
    mode: str
    language: str
    text: str


@dataclass(frozen=True)
class ReadingMatchResult:
    transcript: str
    match_ratio: float | None
    status: str
    differences: tuple[str, ...]
    matcher_version: str = READING_MATCHER_VERSION


@dataclass(frozen=True)
class ReadingScriptSentence:
    sequence_index: int
    page_number: int
    text: str
    script_version: str = READING_SCRIPT_VERSION


def pronunciation_stars(accuracy_score: float) -> int:
    """Map Azure's hundred-mark accuracy score to the product star contract."""

    score = max(0.0, min(float(accuracy_score), 100.0))
    if score < 70.0:
        return 1
    if score <= 90.0:
        return 2
    return 3


def build_reading_script(
    lesson_excerpt: str,
    *,
    subject: str,
) -> tuple[ReadingScriptSentence, ...]:
    """Extract source-verbatim body sentences from a page-marked lesson excerpt."""

    normalized_subject = subject.strip().casefold()
    if normalized_subject not in {"chinese", "english"}:
        return ()
    pages = _page_excerpts(lesson_excerpt)
    sentences: list[ReadingScriptSentence] = []
    for page_number, page_text in pages:
        skip_prompt_questions = False
        for raw_line in page_text.splitlines():
            line = " ".join(raw_line.split()).strip()
            if not line or _is_reading_noise_line(line, normalized_subject):
                continue
            if _is_instruction_line(line, normalized_subject):
                skip_prompt_questions = True
                continue
            if skip_prompt_questions and line.endswith(("?", "？")):
                continue
            skip_prompt_questions = False
            for sentence in _split_source_sentences(line, normalized_subject):
                if _is_body_sentence(sentence, normalized_subject):
                    sentences.append(
                        ReadingScriptSentence(
                            sequence_index=len(sentences) + 1,
                            page_number=page_number,
                            text=sentence,
                        )
                    )
    return tuple(sentences)


def reading_strategy(subject: str, school_stage: str) -> str:
    normalized_subject = subject.strip().casefold()
    normalized_stage = school_stage.strip().casefold()
    if normalized_subject == "chinese":
        if normalized_stage == "primary":
            return "小学语文：教师先示范，学生短句或短段跟读，再独立朗读；短课文和古诗可以全文朗读。"
        return "初高中语文：先独立朗读重点段落；古诗文采用示范、分句跟读和整段朗读。"
    if normalized_subject == "english":
        if normalized_stage == "primary":
            return "小学英语：词组或句子先听读，再跟读，最后独立朗读。"
        if normalized_stage == "junior_high":
            return "初中英语：优先安排对话分角色朗读或短段朗读。"
        return "高中英语：重点段落独立朗读，难句再听读和跟读。"
    return ""


def validate_reading_task(
    payload: dict[str, Any],
    *,
    subject: str,
    school_stage: str,
    lesson_excerpt: str,
    page_count: int,
) -> ReadingTask:
    del school_stage
    normalized_subject = subject.strip().casefold()
    if normalized_subject not in {"chinese", "english"}:
        raise ValueError("Reading tasks are only regular preview tasks for Chinese and English")
    try:
        page_number = int(payload.get("page_number", 0))
    except (TypeError, ValueError) as exc:
        raise ValueError("Reading-task page is invalid") from exc
    if page_number < 1 or page_number > page_count:
        raise ValueError("Reading-task page is out of range")
    mode = str(payload.get("mode", "")).strip().casefold()
    if mode not in READING_MODES:
        raise ValueError("Reading-task mode is invalid")
    language = str(payload.get("language", "")).strip()
    expected_language = "zh-CN" if normalized_subject == "chinese" else "en-US"
    if language != expected_language:
        raise ValueError("Reading-task language does not match the subject")
    text = " ".join(str(payload.get("text", "")).split()).strip()
    if not text:
        raise ValueError("Reading-task text is empty")
    page_excerpt = _excerpt_for_page(lesson_excerpt, page_number)
    if _without_whitespace(text) not in _without_whitespace(page_excerpt):
        raise ValueError("Reading-task text must be verbatim current lesson text")
    if normalized_subject == "chinese":
        character_count = len(re.findall(r"[\u3400-\u9fffA-Za-z0-9]", text))
        if character_count > 300:
            raise ValueError("Chinese reading task exceeds 300 content characters")
    else:
        word_count = len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", text))
        if word_count > 100:
            raise ValueError("English reading task exceeds 100 words")
    return ReadingTask(page_number=page_number, mode=mode, language=language, text=text)


def match_reading_content(
    target_text: str,
    transcript: str,
    *,
    language: str,
    transcript_confidence: float | None = None,
) -> ReadingMatchResult:
    cleaned_transcript = " ".join(transcript.split()).strip()
    if transcript_confidence is not None and transcript_confidence < 0.45:
        return ReadingMatchResult(
            transcript=cleaned_transcript,
            match_ratio=None,
            status="low_confidence",
            differences=(),
        )
    target_units = _match_units(target_text, language)
    transcript_units = _match_units(cleaned_transcript, language)
    if not target_units or not transcript_units:
        return ReadingMatchResult(
            transcript=cleaned_transcript,
            match_ratio=None,
            status="low_confidence",
            differences=(),
        )
    matcher = SequenceMatcher(a=target_units, b=transcript_units, autojunk=False)
    ratio = round(matcher.ratio(), 4)
    differences: list[str] = []
    separator = " " if language.casefold().startswith("en") else ""
    for tag, start_a, end_a, start_b, end_b in matcher.get_opcodes():
        if tag == "equal":
            continue
        expected = separator.join(target_units[start_a:end_a])
        observed = separator.join(transcript_units[start_b:end_b])
        if tag == "delete" and expected:
            differences.append(f"漏读：{expected}")
        elif tag == "replace":
            differences.append(f"可能替换：{expected or '无'} → {observed or '无'}")
        elif tag == "insert" and observed:
            differences.append(f"可能多读：{observed}")
        if len(differences) >= 8:
            break
    return ReadingMatchResult(
        transcript=cleaned_transcript,
        match_ratio=ratio,
        status="matched" if ratio >= 0.97 else "needs_practice",
        differences=tuple(differences),
    )


def _excerpt_for_page(excerpt: str, page_number: int) -> str:
    marker = re.compile(r"\[lesson_page=(\d+)\]", flags=re.IGNORECASE)
    matches = list(marker.finditer(excerpt))
    if not matches:
        return excerpt
    for index, match in enumerate(matches):
        if int(match.group(1)) != page_number:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(excerpt)
        return excerpt[match.end() : end]
    return ""


def _page_excerpts(excerpt: str) -> tuple[tuple[int, str], ...]:
    marker = re.compile(r"\[lesson_page=(\d+)\]", flags=re.IGNORECASE)
    matches = list(marker.finditer(excerpt))
    if not matches:
        return ((1, excerpt),)
    pages: list[tuple[int, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(excerpt)
        pages.append((int(match.group(1)), excerpt[match.end() : end]))
    return tuple(pages)


def _is_reading_noise_line(line: str, subject: str) -> bool:
    if re.fullmatch(r"(?:page\s*)?\d+", line, flags=re.IGNORECASE):
        return True
    folded = line.casefold().strip(" ：:")
    english_labels = (
        "words and expressions",
        "word list",
        "vocabulary",
        "unit ",
        "lesson ",
    )
    chinese_labels = ("生字", "词语表", "课后练习", "语文园地", "单元")
    if subject == "english":
        return folded.startswith(english_labels) or not re.search(r"[A-Za-z]", line)
    return folded.startswith(chinese_labels) or not re.search(r"[\u3400-\u9fff]", line)


def _is_instruction_line(line: str, subject: str) -> bool:
    folded = line.casefold().strip()
    if subject == "english":
        return bool(
            re.match(
                r"^(?:read|listen|look|answer|match|choose|write|complete|talk|work|practice|exercise)\b",
                folded,
            )
        )
    return bool(re.match(r"^(?:读一读|想一想|说一说|写一写|回答|练习|完成|选择|讨论)", line))


def _split_source_sentences(line: str, subject: str) -> tuple[str, ...]:
    pattern = r"[^.!?]+[.!?]" if subject == "english" else r"[^。！？]+[。！？]"
    return tuple(match.group(0).strip() for match in re.finditer(pattern, line))


def _is_body_sentence(sentence: str, subject: str) -> bool:
    if subject == "english":
        return len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", sentence)) >= 3
    return len(re.findall(r"[\u3400-\u9fff]", sentence)) >= 3


def _without_whitespace(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", value).split())


def _match_units(value: str, language: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    if language.casefold().startswith("en"):
        return re.findall(r"[a-z]+(?:'[a-z]+)?|\d+", normalized)
    return re.findall(r"[\u3400-\u9fffA-Za-z0-9]", normalized)
