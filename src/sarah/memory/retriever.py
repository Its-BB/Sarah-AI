from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sarah.memory.store import MemoryStore


def _score(entry: dict[str, Any], query: str) -> float:
  query_tokens = set(query.lower().split())
  value_tokens = set(str(entry.get("value", "")).lower().split())
  key_tokens = set(str(entry.get("key", "")).lower().split())
  overlap = len(query_tokens.intersection(value_tokens.union(key_tokens)))
  trust = float(entry.get("trust", 0.5))
  created_raw = entry.get("created_at", "")
  recency_boost = 0.0
  if created_raw:
    created = datetime.fromisoformat(created_raw)
    age_days = max((datetime.now(tz=timezone.utc) - created).days, 0)
    recency_boost = max(0.0, 1.0 - (age_days / 30.0))
  return overlap + trust + recency_boost


class MemoryRetriever:
  def __init__(self, store: MemoryStore) -> None:
    self.store = store

  def retrieve(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
    memories = self.store.query_memories(query=query, limit=30)
    ranked = sorted(memories, key=lambda item: _score(item, query), reverse=True)
    return ranked[:limit]
