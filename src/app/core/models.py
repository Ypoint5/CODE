"""Shared domain models for tutoring workflows."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum


class Subject(str, Enum):
    MATH = "math"
    CHINESE = "chinese"
    ENGLISH = "english"
    SCIENCE = "science"
    HISTORY = "history"
    GEOGRAPHY = "geography"
    POLITICS = "politics"
    PHYSICS = "physics"
    CHEMISTRY = "chemistry"
    BIOLOGY = "biology"
    OTHER = "other"


@dataclass(frozen=True)
class TextbookMetadata:
    subject: Subject
    grade_level: str
    school_stage: str
    publisher: str = ""
    edition: str = ""
    volume: str = ""
    general_teaching_mode: str = ""
    confidence: float = 0.0
    status: str = "waiting_model"
    evidence: tuple[str, ...] = ()


class StarLevel(IntEnum):
    ONE = 1
    TWO = 2
    THREE = 3
    FOUR = 4
    FIVE = 5


class LessonPhase(str, Enum):
    SURFACE_START = "surface_start"
    POINT = "point"
    LINE = "line"
    SURFACE_END = "surface_end"


class QuestionType(str, Enum):
    PREVIEW_CHECK = "preview_check"
    FOUNDATIONAL = "foundational"
    PRACTICE = "practice"
    EXTENSION = "extension"
    MENTAL_VISUALIZATION = "mental_visualization"


class TeachingStageKind(str, Enum):
    PREVIEW_GUIDE = "preview_guide"
    CONTENT_EXPLANATION = "content_explanation"
    TEXTBOOK_EXERCISE = "textbook_exercise"
    AI_EXERCISE = "ai_exercise"
    LEARNING_REPORT = "learning_report"


@dataclass(frozen=True)
class KnowledgePoint:
    code: str
    title: str
    subject: Subject
    prerequisites: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExamSignal:
    knowledge_code: str
    exam_year: int
    source_id: str
    question_count: int = 1
    score_points: float = 1.0


@dataclass(frozen=True)
class WeightedKnowledgePoint:
    point: KnowledgePoint
    raw_score: float
    normalized_weight: float
    star_level: StarLevel
    evidence_count: int
    source_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class SubjectStrategy:
    subject: Subject
    primary_focus: tuple[str, ...]
    dialogue_moves: tuple[str, ...]
    practice_bias: tuple[str, ...]
    diagram_policy: str


@dataclass(frozen=True)
class LessonSegment:
    phase: LessonPhase
    title: str
    knowledge_codes: tuple[str, ...]
    minutes: int
    rationale: str
    question_count: int = 0


@dataclass(frozen=True)
class LessonOutline:
    subject: Subject
    title: str
    segments: tuple[LessonSegment, ...]
    priority_codes: tuple[str, ...]
    pre_class_check_count: int
    estimated_minutes: int


@dataclass(frozen=True)
class AssessmentItemSpec:
    sequence: int
    question_type: QuestionType
    knowledge_code: str
    difficulty: int
    cognitive_goal: str
    requires_mental_image: bool = False


@dataclass(frozen=True)
class AssessmentBlueprint:
    lesson_title: str
    items: tuple[AssessmentItemSpec, ...]


@dataclass(frozen=True)
class TeachingStage:
    stage_id: str
    kind: TeachingStageKind
    title: str
    minutes: int
    page_number: int
    tutor_goal: str
    learner_action: str
    question_source: str


@dataclass(frozen=True)
class TeachingSessionPlan:
    session_index: int
    title: str
    page_start: int
    page_end: int
    estimated_minutes: int
    stages: tuple[TeachingStage, ...]


@dataclass(frozen=True)
class LessonTeachingPlan:
    lesson_id: str
    lesson_title: str
    subject: str
    source_pdf_url: str
    page_start: int
    page_end: int
    context_scope: str
    sessions: tuple[TeachingSessionPlan, ...]


@dataclass
class MistakeEntry:
    student_id: str
    knowledge_code: str
    question_id: str
    lesson_id: str
    error_reason: str
    attempts: int = 1
    review_count: int = 0
    last_seen_at: str = ""
    tags: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class SocraticContract:
    subject: Subject
    guardrails: tuple[str, ...]
    allowed_moves: tuple[str, ...]
    forbidden_moves: tuple[str, ...]


@dataclass(frozen=True)
class PhilosophyStorySpec:
    theme_key: str
    goal_key: str
    prompt_key: str
    max_minutes: int = 3
