import json
from collections import Counter
from pathlib import Path


def test_subject_teaching_research_has_required_distribution_and_provenance() -> None:
    path = Path("data/processed/subject_teaching_research.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    records = payload["records"]
    counts = Counter(record["subject"] for record in records)

    assert len(records) == 64
    assert payload["coverage_status"] == "subject_stage_seed"
    assert payload["grade_level_complete"] is False
    assert counts == {
        "chinese": 6,
        "math": 6,
        "english": 6,
        "history": 6,
        "geography": 6,
        "politics": 6,
        "physics": 6,
        "chemistry": 6,
        "biology": 6,
        "other": 10,
    }
    source_keys = {(record["source_url"], record["resource_title"]) for record in records}
    assert len(source_keys) == 64
    for record in records:
        assert record["resource_title"]
        assert record["source_url"].startswith("https://")
        assert record["accessed_at"] == "2026-07-12"
        assert record["source_kind"] in {"lesson_design", "lesson_case", "micro_lesson"}
        assert record["preview_pattern"]
        assert record["explanation_pattern"]
        assert record["limitations"]
