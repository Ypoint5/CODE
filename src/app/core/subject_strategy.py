"""Subject-specific tutoring strategy."""

from __future__ import annotations

from app.core.models import Subject, SubjectStrategy


_STRATEGIES: dict[Subject, SubjectStrategy] = {
    Subject.MATH: SubjectStrategy(
        subject=Subject.MATH,
        primary_focus=(
            "visual reasoning",
            "model building",
            "calculation fluency",
            "step-by-step proof or derivation",
        ),
        dialogue_moves=(
            "ask the student to draw or imagine the relation",
            "ask which quantity is known and which is unknown",
            "compare numeric and geometric interpretations",
            "request a smaller similar example",
        ),
        practice_bias=("worked sequence", "near transfer", "slight extension"),
        diagram_policy="Use simple lines, axes, points, labels, and angle marks only.",
    ),
    Subject.CHINESE: SubjectStrategy(
        subject=Subject.CHINESE,
        primary_focus=("reading comprehension", "evidence-based interpretation", "expression structure"),
        dialogue_moves=(
            "ask which sentence supports the view",
            "contrast literal meaning with implied meaning",
            "ask for a concise paraphrase before analysis",
        ),
        practice_bias=("close reading", "evidence citation", "structured response"),
        diagram_policy="Use text structure outlines only; avoid decorative diagrams.",
    ),
    Subject.ENGLISH: SubjectStrategy(
        subject=Subject.ENGLISH,
        primary_focus=("reading comprehension", "grammar in context", "evidence-based inference"),
        dialogue_moves=(
            "ask the student to locate the clue",
            "compare answer choices against the passage",
            "ask for the grammar role in the sentence",
        ),
        practice_bias=("passage evidence", "choice elimination", "sentence transformation"),
        diagram_policy="Use sentence trees or timeline arrows only when helpful.",
    ),
    Subject.SCIENCE: SubjectStrategy(
        subject=Subject.SCIENCE,
        primary_focus=("concept mechanism", "experiment evidence", "model transfer"),
        dialogue_moves=(
            "ask what would change in a controlled comparison",
            "connect observed evidence to the mechanism",
            "ask for a prediction before calculation",
        ),
        practice_bias=("concept check", "experiment analysis", "application transfer"),
        diagram_policy="Use simple force, flow, circuit, or process diagrams only.",
    ),
}


def get_subject_strategy(subject: Subject) -> SubjectStrategy:
    return _STRATEGIES.get(
        subject,
        SubjectStrategy(
            subject=Subject.OTHER,
            primary_focus=("concept clarity", "evidence", "structured expression"),
            dialogue_moves=("ask for the student's current view", "ask for evidence", "ask for a counterexample"),
            practice_bias=("foundation", "application", "review"),
            diagram_policy="Use simple labels and arrows only when they reduce cognitive load.",
        ),
    )
