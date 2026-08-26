from dataclasses import dataclass

from growth_os.goals import effective_goal_objective


@dataclass
class Goal:
    objective: str
    success_definition: str | None = None


def test_effective_goal_objective_preserves_normalized_codes() -> None:
    assert effective_goal_objective(Goal("LEAD_GENERATION")) == "LEAD_GENERATION"


def test_effective_goal_objective_returns_confirmed_custom_goal() -> None:
    goal = Goal("OTHER", "Custom goal: Grow partner referrals\nSuccess: Ten qualified partners")

    assert effective_goal_objective(goal) == "Grow partner referrals"


def test_effective_goal_objective_falls_back_when_custom_value_is_missing() -> None:
    assert effective_goal_objective(Goal("OTHER", "Success: Ten referrals")) == "OTHER"
