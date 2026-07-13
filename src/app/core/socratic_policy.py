"""Socratic tutoring guardrails."""

from __future__ import annotations

from app.core.models import SocraticContract, Subject
from app.core.subject_strategy import get_subject_strategy


DIRECT_ANSWER_MARKERS = (
    "the answer is",
    "correct answer:",
    "so the answer",
    "just write",
    "final answer",
    "\u7b54\u6848\u662f",
    "\u6b63\u786e\u7b54\u6848",
    "\u6700\u7ec8\u7b54\u6848",
    "\u76f4\u63a5\u5199",
    "\u6240\u4ee5\u7b54\u6848",
)


def build_socratic_contract(subject: Subject) -> SocraticContract:
    strategy = get_subject_strategy(subject)
    return SocraticContract(
        subject=subject,
        guardrails=(
            "Do not give the final answer during guided practice.",
            "Use one or two questions at a time to avoid overload.",
            "Ask the student to state evidence, assumptions, or a smaller example.",
            "When the student is stuck, give a hint as a question.",
        ),
        allowed_moves=strategy.dialogue_moves
        + (
            "ask for a comparison",
            "ask for a counterexample",
            "ask the student to verify a step",
        ),
        forbidden_moves=(
            "direct final answer",
            "long lecture before student thinking",
            "decorative or complex illustration",
            "unsupported claim without textbook or exam evidence",
        ),
    )


def violates_direct_answer_policy(tutor_message: str) -> bool:
    lowered = tutor_message.lower()
    return any(marker in lowered for marker in DIRECT_ANSWER_MARKERS)
