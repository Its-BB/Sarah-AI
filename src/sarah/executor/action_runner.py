from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import Any

from sarah.safety.policy_engine import PolicyEngine
from sarah.telemetry.events import EventLogger
from sarah.tools.registry import ToolRegistry


@dataclass(slots=True)
class ActionRunner:
  tools: ToolRegistry
  policy_engine: PolicyEngine
  event_logger: EventLogger
  _voice_switch_handler: Any = field(default=None, init=False)
  max_attempts: int = 3
  initial_backoff_seconds: float = 0.6

  def __post_init__(self) -> None:
    self.tools.register("switch_voice", self._switch_voice)
    self._voice_switch_handler = None

  def bind_voice_switch_handler(self, handler: Any) -> None:
    self._voice_switch_handler = handler

  def run_plan(self, plan: dict[str, Any]) -> dict[str, Any]:
    steps = plan.get("steps", [])
    spoken = str(plan.get("spoken_response", "Done."))
    results: list[dict[str, Any]] = []
    for step in steps:
      decision = self.policy_engine.evaluate(step)
      if not decision.allowed:
        blocked = {"status": "blocked", "reason": decision.reason, "step": step}
        results.append(blocked)
        self.event_logger.emit("action_blocked", blocked)
        continue

      tool_name = str(step.get("tool", ""))
      args = step.get("args", {})
      result = self._execute_with_retries(tool_name, args)
      verification = self.tools.verify_execution(tool_name, args, result)
      result["verification"] = verification
      if not verification.get("verified", False):
        result["status"] = "error"
        if "message" in result:
          result["message"] = (
            f"{result['message']} | verification_failed: {verification.get('message', '')}"
          )
        else:
          result["message"] = f"verification_failed: {verification.get('message', '')}"
        result["recovery"] = self._recovery_hint(tool_name, args, result)
      results.append(result)
      self.event_logger.emit(
        "action_executed",
        {"tool": tool_name, "args": args, "result": result, "evidence": step.get("evidence")},
      )
    if results:
      result_bits = [str(item.get("message", item.get("status", ""))) for item in results]
      spoken = f"{spoken} {'; '.join(bit for bit in result_bits if bit)}".strip()
    return {"spoken_response": spoken, "results": results}

  def _execute_with_retries(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    attempt = 0
    backoff = self.initial_backoff_seconds
    last_result: dict[str, Any] = {"status": "error", "message": "uninitialized"}
    while attempt < self.max_attempts:
      attempt += 1
      try:
        current = self.tools.execute(tool_name, args)
      except Exception as error:
        current = {"status": "error", "message": str(error)}
      current["attempt"] = attempt

      if current.get("status") == "ok":
        return current

      last_result = current
      if attempt < self.max_attempts:
        time.sleep(backoff)
        backoff = min(backoff * 2.0, 3.0)

    return last_result

  def _recovery_hint(
    self,
    tool_name: str,
    args: dict[str, Any],
    result: dict[str, Any],
  ) -> str:
    if tool_name == "send_instagram_message":
      return (
        "Try reopening Instagram inbox, verify login state, and resend with explicit target username."
      )
    if tool_name == "open_browser":
      return "Try switching browser to chromium and retry."
    if tool_name == "open_app":
      return f"Try using the exact executable name for '{args.get('app_name', '')}'."
    if tool_name == "remember_note":
      return "Try a shorter key and avoid special characters."
    return f"Retry later or ask Sarah to run '{tool_name}' with more details."

  def _switch_voice(self, args: dict[str, Any]) -> dict[str, Any]:
    if self._voice_switch_handler is None:
      return {"status": "error", "message": "Voice router not attached"}
    provider = str(args.get("provider", "local"))
    message = self._voice_switch_handler(provider)
    return {"status": "ok", "message": message}
