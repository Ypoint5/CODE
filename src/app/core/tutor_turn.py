"""Pure Socratic tutor turn construction."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.core.socratic_policy import violates_direct_answer_policy
from app.i18n.subject_prompt_profiles import build_subject_prompt
from app.core.reading import reading_strategy

PROMPT_VERSION = "stu-conversational-lesson-turn-v4"
PREVIEW_EVIDENCE_KEYS = (
    "material_engaged",
    "prior_knowledge",
    "initial_understanding",
    "uncertainty",
)


@dataclass(frozen=True)
class TutorTurnRequest:
    lesson_title: str
    subject: str
    context_scope: str
    stage_id: str
    stage_title: str
    stage_goal: str
    learner_action: str
    question_source: str
    page_label: str
    lesson_excerpt: str
    student_message: str
    stage_kind: str = "preview_guide"
    lesson_mode: str = "teaching"
    page_number: int = 1
    page_count: int = 1
    conversation_history: tuple[str, ...] = ()
    question_id: str = ""
    lesson_id: str = ""
    book_id: str = ""
    session_id: str = ""
    grade_level: str = "unknown"
    school_stage: str = "unknown"
    publisher: str = ""
    edition: str = ""
    general_teaching_mode: str = ""
    preview_diagnostic_summary: str = ""
    reading_focus: tuple[str, ...] = ()
    metadata_status: str = "unknown"


@dataclass(frozen=True)
class TutorTurnResponse:
    reply: str
    provider: str
    model: str
    status: str
    prompt_version: str = PROMPT_VERSION
    fallback_used: bool = False
    page_number: int = 1
    answer_status: str = "unknown"
    stage_complete: bool = False
    next_stage_kind: str = ""
    lesson_complete: bool = False
    mistake_recorded: bool = False
    session_id: str = ""
    turn_id: str = ""
    conversation_available: bool = True
    stage_access: str = "current"
    preview_evidence: tuple[str, ...] = ()
    reading_task: dict[str, object] | None = None
    metadata_status: str = "unknown"


@dataclass(frozen=True)
class TutorReplyMetadata:
    reply: str
    page_number: int | None
    answer_status: str
    stage_complete: bool
    lesson_complete: bool
    preview_evidence: tuple[str, ...] = ()
    reading_task: dict[str, object] | None = None


def build_tutor_instructions(
    subject: str,
    context_scope: str,
    lesson_mode: str = "teaching",
    stage_kind: str = "preview_guide",
    school_stage: str = "unknown",
    general_teaching_mode: str = "",
) -> str:
    normalized_subject = subject.strip().casefold()
    teacher_prompt = build_subject_prompt(
        normalized_subject,
        school_stage,
        stage_kind,
        general_teaching_mode,
    )

    mode_rules = _mode_instructions(lesson_mode, normalized_subject, stage_kind)
    reading_rules = reading_strategy(normalized_subject, school_stage) if stage_kind == "preview_guide" else ""
    protocol = "\n".join(
        [
            "System boundaries:",
            f"- Context scope is {context_scope}; use only the selected lesson page excerpts and supplied conversation history.",
            "- Page excerpts use [lesson_page=n]. Never cite a page that is absent from the supplied excerpts.",
            "- If the subject is not English, the visible teacher reply must contain no English words.",
            "- Start the lesson yourself when no learner answer or conversation history is supplied.",
            "- End every reply with [[PAGE:n]] using the one lesson page that best supports the turn.",
            "- End every reply with one of [[RESULT:correct]], [[RESULT:incorrect]], or [[RESULT:unknown]].",
            "- Add [[STAGE_COMPLETE]] only when the active stage goal and learner action are fully complete.",
            "- During preview only, add [[PREVIEW_EVIDENCE:key1,key2]] using only material_engaged, prior_knowledge, initial_understanding, and uncertainty when the learner's actual message provides that evidence.",
            "- During Chinese or English preview only, after the learner has observed the material and silently browsed or read it, you may add one [[READING_TASK:{\"page_number\":n,\"mode\":\"listen_follow|independent|role_reading|recitation\",\"language\":\"zh-CN|en-US\",\"text\":\"verbatim excerpt\"}]] marker.",
            "- Select a short verbatim passage tied to a textbook exercise, a key idea, or a likely reading difficulty. It must stay within one active lesson page. Use a whole text only when Chinese is at most 300 characters or English is at most 100 words.",
            "- Reading is optional evidence and never a prerequisite for preview completion. Do not claim pronunciation, tone, stress, fluency, or emotion scoring.",
            "- Do not emit a completion marker for a later stage or for the whole lesson.",
            "- Never invent textbook facts, current developments, sources, evidence, or learner performance.",
            "- The markers are machine-only. Never explain them to the learner.",
        ]
    )
    reading_section = f"\n\nReading task strategy:\n{reading_rules}" if reading_rules else ""
    return f"{teacher_prompt}\n\n{mode_rules}{reading_section}\n\n{protocol}"


def build_tutor_input(request: TutorTurnRequest) -> str:
    excerpt = request.lesson_excerpt.strip() or "not_available"
    student_message = request.student_message.strip() or "The learner has not answered yet."
    history = "\n".join(request.conversation_history) or "not_available"
    interaction = (
        "Start the lesson now and ask the first question."
        if not request.student_message.strip() and not request.conversation_history
        else "Respond to the learner and advance by exactly one question."
    )
    return "\n".join(
        [
            f"Prompt version: {PROMPT_VERSION}",
            f"Lesson mode: {request.lesson_mode}",
            f"Lesson: {request.lesson_title}",
            f"Detected grade: {request.grade_level}",
            f"Detected school stage: {request.school_stage}",
            f"Detected publisher and edition: {request.publisher} {request.edition}".strip(),
            f"General teaching mode: {request.general_teaching_mode or 'not_applicable'}",
            f"Stage id: {request.stage_id}",
            f"Stage kind: {request.stage_kind}",
            f"Stage title: {request.stage_title}",
            f"Stage goal: {request.stage_goal}",
            f"Learner expected action: {request.learner_action}",
            f"Question source: {request.question_source}",
            f"Page target: {request.page_label}",
            f"Visible lesson page: {request.page_number} of {request.page_count}",
            "Selected lesson PDF excerpt:",
            excerpt,
            "Conversation history:",
            history,
            "Preview diagnostic summary:",
            request.preview_diagnostic_summary or "not_available",
            "Reading focus from prior content matching:",
            "\n".join(request.reading_focus) or "not_available",
            "Learner message:",
            student_message,
            interaction,
        ]
    )


def build_local_fallback_reply(request: TutorTurnRequest, reason: str = "") -> str:
    del reason
    if request.subject.casefold() == "english":
        if not request.student_message.strip() and not request.conversation_history:
            return "Let us begin. Please read the visible textbook page first. What do you predict this lesson will be about? Answer in one English sentence."
        return "Please look at the visible page again. Which sentence or phrase supports your idea? Answer in English with one piece of textual evidence."
    if not request.student_message.strip() and not request.conversation_history:
        if request.lesson_mode == "assessment":
            return "我们开始课后回测。请先看当前页的第一道课后题，只读题目要求：它让你完成什么任务？请用一句话回答。"
        return "我们开始上课。先看当前教材页，不急着计算：你观察到的第一个关键信息是什么？请只说一个。"
    base = (
        "\u6211\u5148\u4e0d\u76f4\u63a5\u7ed9\u7b54\u6848\u3002"
        "\u8bf7\u4f60\u770b\u5f53\u524d\u9875\uff0c\u5148\u8bf4\u51fa\u4e00\u4e2a\u4f60\u89c2\u5bdf\u5230\u7684\u6761\u4ef6\uff0c"
        "\u518d\u8bf4\u5b83\u548c\u9898\u76ee\u8981\u6c42\u6709\u4ec0\u4e48\u5173\u7cfb\uff1f"
    )
    if not request.lesson_excerpt.strip():
        base = (
            "\u6211\u73b0\u5728\u8fd8\u6ca1\u8bfb\u5230\u8fd9\u4e00\u9875\u7684\u53ef\u7528\u6587\u672c\u3002"
            "\u8bf7\u4f60\u5148\u628a\u9898\u5e72\u6216\u56fe\u4e2d\u5173\u952e\u6761\u4ef6\u8bf4\u51fa\u6765\uff0c"
            "\u6211\u7528\u63d0\u95ee\u5e2e\u4f60\u63a8\u4e0b\u4e00\u6b65\u3002"
        )
    return base


def apply_tutor_guardrail(reply: str, request: TutorTurnRequest) -> tuple[str, bool]:
    if violates_direct_answer_policy(reply):
        return build_local_fallback_reply(request, reason="guardrail"), True
    return reply, False


def extract_tutor_reply_metadata(reply: str) -> TutorReplyMetadata:
    page_match = re.search(r"\[\[PAGE:(\d+)\]\]", reply, flags=re.IGNORECASE)
    result_match = re.search(
        r"\[\[RESULT:(correct|incorrect|unknown)\]\]",
        reply,
        flags=re.IGNORECASE,
    )
    legacy_lesson_complete = bool(
        re.search(r"\[\[(?:LESSON|ASSESSMENT)_COMPLETE\]\]", reply, flags=re.IGNORECASE)
    )
    stage_complete = bool(re.search(r"\[\[STAGE_COMPLETE\]\]", reply, flags=re.IGNORECASE)) or legacy_lesson_complete
    evidence_match = re.search(r"\[\[PREVIEW_EVIDENCE:([^\]]*)\]\]", reply, flags=re.IGNORECASE)
    evidence = ()
    if evidence_match:
        requested = {item.strip().casefold() for item in evidence_match.group(1).split(",")}
        evidence = tuple(key for key in PREVIEW_EVIDENCE_KEYS if key in requested)
    reading_task = None
    reading_match = re.search(r"\[\[READING_TASK:(\{.*?\})\]\]", reply, flags=re.IGNORECASE | re.DOTALL)
    if reading_match:
        try:
            raw_reading_task = json.loads(reading_match.group(1))
        except (json.JSONDecodeError, TypeError):
            raw_reading_task = None
        if isinstance(raw_reading_task, dict):
            reading_task = raw_reading_task
    visible_reply = re.sub(
        r"\[\[(?:PAGE:\d+|RESULT:(?:correct|incorrect|unknown)|PREVIEW_EVIDENCE:[^\]]*|READING_TASK:\{.*?\}|STAGE_COMPLETE|LESSON_COMPLETE|ASSESSMENT_COMPLETE)\]\]",
        "",
        reply,
        flags=re.IGNORECASE,
    ).strip()
    return TutorReplyMetadata(
        reply=visible_reply,
        page_number=int(page_match.group(1)) if page_match else None,
        answer_status=result_match.group(1).casefold() if result_match else "unknown",
        stage_complete=stage_complete,
        lesson_complete=legacy_lesson_complete,
        preview_evidence=evidence,
        reading_task=reading_task,
    )


def _mode_instructions(lesson_mode: str, subject: str, stage_kind: str) -> str:
    stage_rules = {
        "preview_guide": "Only run the preview guide: activate prior knowledge and ask what the learner notices before explanation.",
        "content_explanation": "Only run the content explanation: teach the selected lesson in small steps with checks after each idea.",
        "textbook_exercise": "Only guide the textbook exercises one at a time. Do not add extension questions yet.",
        "ai_exercise": "Only run 3-5 deeper near-transfer questions one at a time after the textbook work.",
    }.get(stage_kind, "Stay inside the active stage goal supplied in the request.")
    if lesson_mode == "assessment":
        if subject == "english":
            return (
                "This is the after-class assessment workspace. Guide any unfinished textbook after-class exercises one by one, "
                "Mark each learner answer correct, incorrect, or unknown. " + stage_rules
            )
        return (
            "当前是独立的课后回测页面，不进行常规授课。每次只出一题并等待回答；错误时只引导订正。"
            f"当前步骤要求：{stage_rules}"
        )
    if subject == "english":
        return "This is the main lesson workspace. " + stage_rules
    return f"当前是课堂学习页面。只推进当前步骤；课后题和加深练习在独立回测页面完成。当前步骤要求：{stage_rules}"
