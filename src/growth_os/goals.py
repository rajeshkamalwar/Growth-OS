from __future__ import annotations

from typing import Protocol


class StoredGoal(Protocol):
    objective: str
    success_definition: str | None


def effective_goal_objective(goal: StoredGoal) -> str:
    """Return the confirmed custom objective while preserving normalized storage codes."""
    if goal.objective != "OTHER" or not goal.success_definition:
        return goal.objective
    prefix = "Custom goal: "
    for line in goal.success_definition.splitlines():
        if line.startswith(prefix) and line.removeprefix(prefix).strip():
            return line.removeprefix(prefix).strip()
    return goal.objective
