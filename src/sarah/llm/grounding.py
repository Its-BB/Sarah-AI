from __future__ import annotations

from typing import Any


class GroundingVerifier:
  REQUIRED_EVIDENCE_TYPES = {"live_observation", "memory", "user_stated"}

  def verify_plan(self, plan: dict[str, Any]) -> dict[str, Any]:
    steps = plan.get("steps", [])
    issues: list[str] = []
    for index, step in enumerate(steps):
      evidence = step.get("evidence", "user_stated")
      if evidence not in self.REQUIRED_EVIDENCE_TYPES:
        issues.append(f"step_{index}_invalid_evidence")
      if "tool" not in step:
        issues.append(f"step_{index}_missing_tool")
    return {"ok": len(issues) == 0, "issues": issues}
