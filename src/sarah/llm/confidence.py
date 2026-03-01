from __future__ import annotations

from typing import Any


class ConfidenceGate:
  def score(self, plan: dict[str, Any], evidence_count: int) -> float:
    steps = plan.get("steps", [])
    has_response = bool(plan.get("spoken_response"))
    tool_steps = sum(1 for step in steps if step.get("tool"))
    base = 0.3 if has_response else 0.1
    base += min(evidence_count * 0.1, 0.4)
    base += min(tool_steps * 0.1, 0.3)
    return min(base, 1.0)

  def should_ask_clarification(self, score: float, threshold: float = 0.5) -> bool:
    return score < threshold
