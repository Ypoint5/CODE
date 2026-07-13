from app.core.models import Subject
from app.core.philosophy_story import select_story_spec
from app.core.socratic_policy import build_socratic_contract, violates_direct_answer_policy


def test_socratic_contract_forbids_direct_answers() -> None:
    contract = build_socratic_contract(Subject.MATH)

    assert "direct final answer" in contract.forbidden_moves
    assert any("Do not give the final answer" in rule for rule in contract.guardrails)


def test_direct_answer_marker_detects_policy_violation() -> None:
    assert violates_direct_answer_policy("The answer is 42.")
    assert not violates_direct_answer_policy("What smaller example could you try first?")


def test_story_selection_cycles_through_one_story_spec() -> None:
    first = select_story_spec(0)
    sixth = select_story_spec(5)

    assert first.theme_key == "independent_thinking"
    assert sixth.theme_key == first.theme_key
    assert first.max_minutes == 3
