from __future__ import annotations

from sarah.context.activity_monitor import ActivityMonitor
from sarah.memory.retriever import MemoryRetriever
from sarah.memory.store import MemoryStore


class DummyOllama:
  def evaluate_proactive_context(self, context):
    return {
      "should_nudge": True,
      "nudge_text": "You have focus goals active. Want me to reduce distractions?",
      "reason": "goal_mismatch",
      "risk": "low",
      "suggested_tool": "",
      "suggested_args": {},
    }


def test_exam_mode_nudge(tmp_path):
  store = MemoryStore(str(tmp_path / "memory.sqlite3"))
  monitor = ActivityMonitor(
    ollama=DummyOllama(),
    memory_retriever=MemoryRetriever(store),
    exam_mode=True,
    cooldown_minutes=0,
  )
  prompt = monitor.poll()
  assert prompt is not None
  assert "focus" in prompt.lower()
