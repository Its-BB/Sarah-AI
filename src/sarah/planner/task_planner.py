from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from sarah.context.context_builder import ContextPacket
from sarah.context.context_builder import ContextBuilder
from sarah.llm.confidence import ConfidenceGate
from sarah.llm.grounding import GroundingVerifier
from sarah.llm.ollama_client import OllamaClient


@dataclass(slots=True)
class TaskPlanner:
  ollama: OllamaClient
  context_builder: ContextBuilder
  grounding: GroundingVerifier
  confidence_gate: ConfidenceGate
  tool_specs_provider: Callable[[], list[dict[str, Any]]] | None = None

  def _is_conversational_utterance(self, text: str) -> bool:
    lowered = text.strip().lower()
    action_hints = {
      "open",
      "close",
      "send",
      "message",
      "msg",
      "delete",
      "switch",
      "remember",
      "forget",
      "enable",
      "disable",
      "run",
      "start",
      "stop",
    }
    return not any(token in lowered.split() for token in action_hints)

  def build_plan(self, utterance: str, context_packet: ContextPacket | None = None) -> dict[str, Any]:
    text = utterance.strip()
    if not text:
      return {"intent": "no_input", "spoken_response": "I did not catch that.", "steps": []}

    context = context_packet or self.context_builder.build(text)
    if self._is_conversational_utterance(text):
      try:
        reply = self.ollama.generate_conversation_reply(
          user_prompt=text,
          assistant_persona=context.assistant_persona,
          adaptive_profile=context.adaptive_profile,
        )
      except Exception:
        reply = "Hey, I am here with you. Tell me what is on your mind."
      return {
        "intent": "conversation",
        "spoken_response": reply or "Hey, I am here. How are you feeling right now?",
        "steps": [],
        "grounding": {"ok": True, "issues": []},
        "confidence": 0.95,
      }

    try:
      tool_specs = self.tool_specs_provider() if self.tool_specs_provider else []
      plan = self.ollama.generate_plan(
        text,
        tool_specs=tool_specs,
        evidence=context.evidence,
        assistant_persona=context.assistant_persona,
        adaptive_profile=context.adaptive_profile,
      )
      return self._validate(plan, len(context.evidence))
    except Exception:
      return {
        "intent": "fallback",
        "spoken_response": "I am uncertain. Please clarify the exact action you want.",
        "steps": [],
      }

  def _validate(self, plan: dict[str, Any], evidence_count: int) -> dict[str, Any]:
    if "intent" not in plan:
      plan["intent"] = "unknown"
    if "spoken_response" not in plan:
      plan["spoken_response"] = "I need more details before I proceed."
    if not isinstance(plan.get("steps"), list):
      plan["steps"] = []

    normalized_steps: list[dict[str, Any]] = []
    for step in plan["steps"]:
      if not isinstance(step, dict):
        continue
      normalized_steps.append(
        {
          "tool": str(step.get("tool", "")),
          "args": step.get("args", {}) if isinstance(step.get("args"), dict) else {},
          "risk": str(step.get("risk", "low")),
          "evidence": str(step.get("evidence", "user_stated")),
        }
      )
    plan["steps"] = normalized_steps

    grounding_result = self.grounding.verify_plan(plan)
    confidence = self.confidence_gate.score(plan, evidence_count=evidence_count)
    plan["grounding"] = grounding_result
    plan["confidence"] = confidence
    has_steps = len(plan["steps"]) > 0
    should_clarify = self.confidence_gate.should_ask_clarification(confidence)
    # Do not block general conversation replies that have no tool actions.
    if (not grounding_result["ok"]) or (has_steps and should_clarify):
      plan["spoken_response"] = (
        "I am not fully confident yet. I can continue after a quick clarification."
      )
      plan["steps"] = []
    return plan
