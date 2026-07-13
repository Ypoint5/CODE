import pytest

from app.core.tutor_turn import (
    TutorTurnRequest,
    apply_tutor_guardrail,
    build_local_fallback_reply,
    build_tutor_input,
    build_tutor_instructions,
    extract_tutor_reply_metadata,
)
from app.i18n.subject_prompt_profiles import build_subject_prompt
from app.services.prompt_settings import SUBJECT_PROMPT_KEYS, save_subject_prompt


def _request() -> TutorTurnRequest:
    return TutorTurnRequest(
        lesson_title="Similarity",
        subject="math",
        context_scope="lesson_pdf_only",
        stage_id="s1-preview",
        stage_title="Preview guide",
        stage_goal="Ask what the learner notices.",
        learner_action="State one condition.",
        question_source="lesson_pdf",
        page_label="original page 1; lesson PDF page 1",
        lesson_excerpt="Triangles ABC and DEF have equal angles.",
        student_message="I see two angles are equal.",
    )


def test_tutor_prompt_is_scoped_to_selected_lesson_pdf() -> None:
    request = _request()

    instructions = build_tutor_instructions(request.subject, request.context_scope)
    input_text = build_tutor_input(request)

    assert "lesson_pdf_only" in instructions
    assert "use only the selected lesson page excerpts" in instructions
    assert "数学学科" in instructions
    assert "每课结束或每约 50 轮对话" not in instructions
    assert "Triangles ABC and DEF" in input_text
    assert "I see two angles are equal" in input_text
    assert "[[STAGE_COMPLETE]]" in instructions
    assert "Stage kind: preview_guide" in input_text


def test_guardrail_replaces_direct_answer() -> None:
    request = _request()

    reply, replaced = apply_tutor_guardrail("The answer is 12.", request)

    assert replaced is True
    assert reply == build_local_fallback_reply(request, reason="guardrail")


def test_english_prompt_uses_supplied_grade_seven_reading_rules() -> None:
    instructions = build_tutor_instructions(
        "english", "lesson_pdf_only", school_stage="primary", stage_kind="preview_guide"
    )

    assert "小学" in instructions
    assert "title or picture" in instructions
    assert "篇章结构" not in instructions


def test_chinese_prompt_uses_supplied_textbook_reading_rules() -> None:
    instructions = build_tutor_instructions(
        "chinese", "lesson_pdf_only", school_stage="junior_high", stage_kind="content_explanation"
    )

    assert "语文学科" in instructions
    assert "初中" in instructions
    assert "精读" in instructions
    assert "提出词句或主题疑问" not in instructions
    assert "You are a patient one-on-one K-12 teacher." not in instructions


def test_all_named_subjects_receive_distinct_stage_profiles() -> None:
    expected = {
        "history": "史料",
        "geography": "空间",
        "politics": "规则",
        "physics": "变量",
        "chemistry": "物质",
        "biology": "结构",
    }
    for subject, marker in expected.items():
        instructions = build_tutor_instructions(
            subject,
            "lesson_pdf_only",
            school_stage="senior_high",
            stage_kind="preview_guide",
        )
        assert marker in instructions
        assert "高中" in instructions


def test_general_course_prompt_uses_detected_teaching_mode() -> None:
    instructions = build_tutor_instructions(
        "other",
        "lesson_pdf_only",
        school_stage="junior_high",
        stage_kind="content_explanation",
        general_teaching_mode="skill_operation",
    )

    assert "技能操作" in instructions
    assert "示范" in instructions


@pytest.mark.parametrize("subject", SUBJECT_PROMPT_KEYS)
def test_every_subject_prompt_includes_shared_teaching_truth_rules(subject) -> None:
    prompt = build_subject_prompt(subject, "junior_high", "content_explanation")

    assert "第一性原理" in prompt
    assert "浅显易懂" in prompt
    assert "教材原述" in prompt
    assert "当前进展" in prompt
    assert "趋势判断" in prompt
    assert "可核验" in prompt


def test_local_subject_strategy_cannot_replace_preview_or_machine_protocol(tmp_path, monkeypatch) -> None:
    save_subject_prompt("math", "Use a learner-created diagram.", base_dir=tmp_path)
    monkeypatch.chdir(tmp_path)

    prompt = build_subject_prompt("math", "primary", "preview_guide")
    instructions = build_tutor_instructions(
        "math",
        "lesson_pdf_only",
        "teaching",
        "preview_guide",
        "primary",
        "",
    )

    assert "Use a learner-created diagram." in prompt
    assert "不要推导正式方法" in prompt
    assert "预习阶段不得据此提前讲解" in prompt
    assert "selected lesson page excerpts" in instructions
    assert "[[STAGE_COMPLETE]]" in instructions
    assert "Never invent" in instructions


def test_reply_metadata_is_removed_from_visible_teacher_text() -> None:
    metadata = extract_tutor_reply_metadata(
        "先看图中的两条线，它们有什么关系？[[PAGE:3]][[RESULT:incorrect]][[ASSESSMENT_COMPLETE]]"
    )

    assert metadata.reply == "先看图中的两条线，它们有什么关系？"
    assert metadata.page_number == 3
    assert metadata.answer_status == "incorrect"
    assert metadata.stage_complete is True
    assert metadata.lesson_complete is True


def test_stage_completion_marker_is_removed_without_claiming_whole_lesson() -> None:
    metadata = extract_tutor_reply_metadata(
        "这个步骤已经完成。[[PAGE:2]][[RESULT:correct]][[STAGE_COMPLETE]]"
    )

    assert metadata.reply == "这个步骤已经完成。"
    assert metadata.stage_complete is True
    assert metadata.lesson_complete is False


def test_preview_evidence_marker_is_whitelisted_and_hidden() -> None:
    metadata = extract_tutor_reply_metadata(
        "你已经说出了观察和疑问。[[PAGE:2]][[RESULT:unknown]]"
        "[[PREVIEW_EVIDENCE:material_engaged,prior_knowledge,invalid,uncertainty]]"
    )

    assert metadata.reply == "你已经说出了观察和疑问。"
    assert metadata.preview_evidence == (
        "material_engaged",
        "prior_knowledge",
        "uncertainty",
    )


def test_reading_task_marker_is_parsed_and_removed_from_teacher_text() -> None:
    metadata = extract_tutor_reply_metadata(
        '请朗读这一句。[[READING_TASK:{"page_number":2,"mode":"listen_follow",'
        '"language":"zh-CN","text":"春天来了"}]][[PAGE:2]][[RESULT:unknown]]'
    )

    assert metadata.reply == "请朗读这一句。"
    assert metadata.reading_task == {
        "page_number": 2,
        "mode": "listen_follow",
        "language": "zh-CN",
        "text": "春天来了",
    }


def test_math_initial_fallback_starts_the_lesson_in_chinese() -> None:
    request = _request()
    initial = TutorTurnRequest(**{**request.__dict__, "student_message": "", "conversation_history": ()})

    reply = build_local_fallback_reply(initial)

    assert "我们开始上课" in reply
    assert "answer" not in reply.casefold()
