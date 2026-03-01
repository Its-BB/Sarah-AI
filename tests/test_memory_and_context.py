from __future__ import annotations

from sarah.context.context_builder import ContextBuilder
from sarah.memory.retriever import MemoryRetriever
from sarah.memory.store import MemoryStore


def test_memory_retrieval_ranks_and_returns_items(tmp_path):
  store = MemoryStore(str(tmp_path / "memory.sqlite3"), ttl_days=30)
  store.store_event(
    category="goal",
    key="exam",
    value={"text": "exam mode enabled and avoid youtube"},
    source="user",
    trust=1.0,
  )
  store.store_event(
    category="preference",
    key="voice",
    value={"text": "prefer elevenlabs voice"},
    source="user",
    trust=0.9,
  )

  builder = ContextBuilder(MemoryRetriever(store), "playful close friend")
  packet = builder.build("exam youtube focus")
  assert packet.evidence
  assert packet.evidence[0]["key"] == "exam"
  assert "friend" in packet.assistant_persona
