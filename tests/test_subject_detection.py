from app.core.models import Subject
from app.core.subject_detection import (
    detect_subject_from_text,
    detect_textbook_metadata,
    parse_model_metadata_response,
)


def test_named_secondary_subjects_are_detected_independently() -> None:
    samples = {
        "八年级物理上册 机械运动": Subject.PHYSICS,
        "九年级化学 人教版 物质构成的奥秘": Subject.CHEMISTRY,
        "七年级生物学 济南版 细胞": Subject.BIOLOGY,
        "七年级地理 人教版 地图": Subject.GEOGRAPHY,
        "高中思想政治 必修一": Subject.POLITICS,
        "中国历史 七年级上册": Subject.HISTORY,
    }
    for text, expected in samples.items():
        assert detect_subject_from_text(text) is expected


def test_textbook_metadata_uses_grade_stage_edition_and_volume_evidence() -> None:
    metadata = detect_textbook_metadata(
        filename="人教版六年级语文上册.pdf",
        sample_text="义务教育教科书 语文 六年级 上册 人民教育出版社 第一单元 草原",
    )

    assert metadata.subject is Subject.CHINESE
    assert metadata.grade_level == "6"
    assert metadata.school_stage == "primary"
    assert metadata.publisher == "人民教育出版社"
    assert metadata.edition == "人教版"
    assert metadata.volume == "上册"
    assert metadata.status == "confirmed"
    assert metadata.confidence >= 0.8
    assert metadata.evidence


def test_unlisted_subject_routes_to_general_teaching_mode() -> None:
    metadata = detect_textbook_metadata(
        filename="七年级信息科技.pdf",
        sample_text="信息科技 Python 程序设计 操作实践 项目任务",
    )

    assert metadata.subject is Subject.OTHER
    assert metadata.school_stage == "junior_high"
    assert metadata.general_teaching_mode == "skill_operation"


def test_unknown_stage_waits_for_model_instead_of_guessing() -> None:
    metadata = detect_textbook_metadata(filename="课程资料.pdf", sample_text="综合学习材料")

    assert metadata.subject is Subject.OTHER
    assert metadata.school_stage == "unknown"
    assert metadata.status == "waiting_model"


def test_model_metadata_response_is_strictly_validated() -> None:
    metadata = parse_model_metadata_response(
        '{"subject":"physics","grade_level":"8","school_stage":"junior_high",'
        '"publisher":"人民教育出版社","edition":"人教版","volume":"上册",'
        '"general_teaching_mode":"","confidence":0.91,"evidence":["封面写有八年级物理"]}'
    )

    assert metadata.subject is Subject.PHYSICS
    assert metadata.school_stage == "junior_high"
    assert metadata.status == "confirmed"


def test_model_metadata_rejects_inconsistent_grade_and_stage() -> None:
    try:
        parse_model_metadata_response(
            '{"subject":"history","grade_level":"6","school_stage":"senior_high",'
            '"confidence":0.9,"evidence":["conflict"]}'
        )
    except ValueError as exc:
        assert "grade" in str(exc).casefold()
    else:
        raise AssertionError("inconsistent model metadata must be rejected")
