from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sarah.safety.confirmation import ask_yes_no


@dataclass(slots=True)
class PolicyDecision:
  allowed: bool
  reason: str


class PolicyEngine:
  HIGH_RISK_ACTIONS = {"send_instagram_message", "delete_file", "purchase_item"}

  def evaluate(self, step: dict[str, Any]) -> PolicyDecision:
    tool_name = str(step.get("tool", ""))
    risk = str(step.get("risk", "low")).lower()
    if tool_name in self.HIGH_RISK_ACTIONS or risk == "high":
      allowed = ask_yes_no(f"High-risk action '{tool_name}'. Execute?")
      return PolicyDecision(allowed=allowed, reason="user_confirmation")
    return PolicyDecision(allowed=True, reason="safe_or_medium_risk")
