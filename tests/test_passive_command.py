from __future__ import annotations

from sarah.context.context_builder import ContextBuilder
from sarah.llm.confidence import ConfidenceGate
from sarah.llm.grounding import GroundingVerifier
from sarah.memory.retriever import MemoryRetriever
from sarah.memory.store import MemoryStore
from sarah.planner.task_planner import TaskPlanner


class DummyOllama:
  def generate_plan(
    self,
    prompt: str,
    tool_specs=None,
    evidence=None,
    assistant_persona=None,
    adaptive_profile=None,
  ):
    return {"intent": "generic", "spoken_response": prompt, "steps": []}


def test_passive_command_without_wake_word(tmp_path):
  store = MemoryStore(str(tmp_path / "memory.sqlite3"))
  planner = TaskPlanner(
    ollama=DummyOllama(),
    context_builder=ContextBuilder(MemoryRetriever(store), "playful close friend"),
    grounding=GroundingVerifier(),
    confidence_gate=ConfidenceGate(),
  )
  plan = planner.build_plan("open calculator")
  assert plan["intent"] in {"generic", "fallback"}
  assert "spoken_response" in plan
