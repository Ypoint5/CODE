"""Post-lesson philosophy or psychology mini-story selection."""

from __future__ import annotations

from app.core.models import PhilosophyStorySpec


_THEME_CYCLE = (
    PhilosophyStorySpec(
        theme_key="independent_thinking",
        goal_key="ask_what_i_think_and_why",
        prompt_key="story.independent_thinking",
    ),
    PhilosophyStorySpec(
        theme_key="evidence_mindset",
        goal_key="state_reasons_not_only_feelings",
        prompt_key="story.evidence_mindset",
    ),
    PhilosophyStorySpec(
        theme_key="principles_and_boundaries",
        goal_key="know_what_can_and_cannot_be_negotiated",
        prompt_key="story.principles_and_boundaries",
    ),
    PhilosophyStorySpec(
        theme_key="responsibility",
        goal_key="consider_consequences_before_choice",
        prompt_key="story.responsibility",
    ),
    PhilosophyStorySpec(
        theme_key="repair_after_error",
        goal_key="correct_mistakes_without_shame_or_escape",
        prompt_key="story.repair_after_error",
    ),
)


def select_story_spec(completed_lesson_count: int) -> PhilosophyStorySpec:
    if completed_lesson_count < 0:
        raise ValueError("completed_lesson_count must be non-negative")
    return _THEME_CYCLE[completed_lesson_count % len(_THEME_CYCLE)]
