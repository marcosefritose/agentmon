"""Analytics schemas for admin dashboard."""

from pydantic import BaseModel


class AgentAnalytics(BaseModel):
    """Analytics for an agent."""

    agent_id: int
    agent_name: str
    runs_count: int
    success_rate: float
    failure_rate: float
    avg_run_score: float | None = None
    avg_step_score: float | None = None
    score_distribution: dict[int, int] = {}
    top_labels: list[tuple[str, int]] = []
    average_steps_per_run: float
    common_failure_step_kinds: list[tuple[str, int]] = []
    runs_over_time: list[dict] = []  # [{date, count, avg_score}]
