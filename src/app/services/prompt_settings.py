"""Safe local persistence for editable subject teaching strategies."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


SUBJECT_PROMPT_KEYS = (
    "chinese",
    "math",
    "english",
    "history",
    "geography",
    "politics",
    "physics",
    "chemistry",
    "biology",
    "other",
)
MAX_SUBJECT_PROMPT_CHARS = 32768
_RESERVED_MARKER = re.compile(r"\[\[[A-Za-z_]+(?::[^\]]*)?\]\]")


@dataclass(frozen=True)
class SubjectPromptDocument:
    subject: str
    text: str
    source: str
    status: str


def load_subject_prompt(
    subject: str,
    *,
    built_in: str,
    base_dir: Path | None = None,
) -> SubjectPromptDocument:
    """Load a validated local strategy or fall back to the built-in strategy."""

    normalized_subject = _validated_subject(subject)
    path = _prompt_path(normalized_subject, base_dir)
    if not path.exists() or not path.is_file():
        return SubjectPromptDocument(
            subject=normalized_subject,
            text=built_in,
            source="built_in",
            status="default",
        )
    try:
        text = path.read_text(encoding="utf-8")
        normalized_text = _validated_prompt_text(text)
    except (OSError, UnicodeError, ValueError):
        return SubjectPromptDocument(
            subject=normalized_subject,
            text=built_in,
            source="built_in",
            status="needs_review",
        )
    return SubjectPromptDocument(
        subject=normalized_subject,
        text=normalized_text,
        source="local",
        status="custom",
    )


def save_subject_prompt(
    subject: str,
    text: str,
    *,
    base_dir: Path | None = None,
) -> Path:
    """Atomically save one editable subject strategy to its fixed allowlisted path."""

    normalized_subject = _validated_subject(subject)
    normalized_text = _validated_prompt_text(text)
    path = _prompt_path(normalized_subject, base_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f"{path.name}.tmp")
    try:
        temporary_path.write_text(normalized_text + "\n", encoding="utf-8")
        os.replace(temporary_path, path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return path


def _validated_subject(subject: str) -> str:
    normalized = subject.strip().casefold()
    if normalized not in SUBJECT_PROMPT_KEYS:
        raise ValueError("Subject prompt key is not allowed")
    return normalized


def _validated_prompt_text(text: str) -> str:
    if "\x00" in text:
        raise ValueError("Subject prompt contains a NUL character")
    normalized = text.strip()
    if not normalized:
        raise ValueError("Subject prompt is required")
    if len(normalized) > MAX_SUBJECT_PROMPT_CHARS:
        raise ValueError("Subject prompt is too long")
    if _RESERVED_MARKER.search(normalized):
        raise ValueError("Subject prompt contains reserved machine marker syntax")
    return normalized


def _prompt_path(subject: str, base_dir: Path | None) -> Path:
    return (base_dir or Path.cwd()) / "data" / "local_prompts" / f"{subject}.md"
