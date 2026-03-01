from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sarah.memory.retriever import MemoryRetriever


@dataclass(slots=True)
class ContextPacket:
  intent_text: str
  evidence: list[dict[str, Any]]
  live_context: dict[str, Any]
  assistant_persona: str
  adaptive_profile: dict[str, Any]


class ContextBuilder:
  def __init__(self, retriever: MemoryRetriever, assistant_persona: str) -> None:
    self.retriever = retriever
    self.assistant_persona = assistant_persona

  def _adaptive_profile(self, intent_text: str) -> dict[str, Any]:
    preference_memories = [
      item for item in self.retriever.retrieve("preference style tone friend", limit=8)
      if item.get("category") in {"preference", "goal", "episodic"}
    ]
    interaction_memories = [
      item for item in self.retriever.retrieve("last_execution user runtime", limit=8)
      if item.get("category") == "episodic"
    ]
    return {
      "preferences": preference_memories,
      "recent_interactions": interaction_memories,
      "query_focus": intent_text,
    }

  def build(self, intent_text: str, live_context: dict[str, Any] | None = None) -> ContextPacket:
    evidence = self.retriever.retrieve(intent_text, limit=5)
    return ContextPacket(
      intent_text=intent_text,
      evidence=evidence,
      live_context=live_context or {},
      assistant_persona=self.assistant_persona,
      adaptive_profile=self._adaptive_profile(intent_text),
    )
