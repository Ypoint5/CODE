from pathlib import Path

import pytest

from app.services.prompt_settings import (
    SUBJECT_PROMPT_KEYS,
    load_subject_prompt,
    save_subject_prompt,
)


def test_subject_prompt_round_trip_uses_fixed_local_path(tmp_path: Path) -> None:
    path = save_subject_prompt("math", "Guide the learner from quantities and relationships.", base_dir=tmp_path)
    document = load_subject_prompt("math", built_in="Built-in math strategy.", base_dir=tmp_path)

    assert path == tmp_path / "data" / "local_prompts" / "math.md"
    assert document.subject == "math"
    assert document.text == "Guide the learner from quantities and relationships."
    assert document.source == "local"
    assert document.status == "custom"


@pytest.mark.parametrize(
    ("subject", "text"),
    [
        ("../math", "valid text"),
        ("unknown", "valid text"),
        ("math", ""),
        ("math", "   "),
        ("math", "bad\x00text"),
        ("math", "[[STAGE_COMPLETE]]"),
        ("math", "x" * 32769),
    ],
    ids=("path", "unknown", "empty", "spaces", "nul", "marker", "oversized"),
)
def test_subject_prompt_save_rejects_unsafe_content(tmp_path: Path, subject: str, text: str) -> None:
    with pytest.raises(ValueError):
        save_subject_prompt(subject, text, base_dir=tmp_path)

    assert not (tmp_path / "data" / "local_prompts").exists()


def test_invalid_existing_prompt_falls_back_to_builtin(tmp_path: Path) -> None:
    prompt_dir = tmp_path / "data" / "local_prompts"
    prompt_dir.mkdir(parents=True)
    (prompt_dir / "english.md").write_text("[[READING_TASK:{}]]", encoding="utf-8")

    document = load_subject_prompt("english", built_in="Safe built-in strategy.", base_dir=tmp_path)

    assert document.text == "Safe built-in strategy."
    assert document.source == "built_in"
    assert document.status == "needs_review"


def test_prompt_subject_allowlist_is_exact() -> None:
    assert SUBJECT_PROMPT_KEYS == (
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
