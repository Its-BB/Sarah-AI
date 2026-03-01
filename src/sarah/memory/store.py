from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any


def _utc_now() -> datetime:
  return datetime.now(tz=timezone.utc)


class MemoryStore:
  def __init__(self, db_path: str, ttl_days: int = 30) -> None:
    self.db_path = Path(db_path)
    self.db_path.parent.mkdir(parents=True, exist_ok=True)
    self.ttl_days = ttl_days
    self.conn = sqlite3.connect(self.db_path)
    self.conn.row_factory = sqlite3.Row
    self._init_schema()

  def _init_schema(self) -> None:
    self.conn.execute(
      """
      CREATE TABLE IF NOT EXISTS memories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL,
        key TEXT NOT NULL,
        value_json TEXT NOT NULL,
        source TEXT NOT NULL,
        trust REAL NOT NULL DEFAULT 0.7,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
      )
      """
    )
    self.conn.commit()

  def store_event(
    self,
    category: str,
    key: str,
    value: dict[str, Any],
    source: str,
    trust: float = 0.7,
  ) -> None:
    now = _utc_now()
    expires = now + timedelta(days=self.ttl_days)
    self.conn.execute(
      """
      INSERT INTO memories (category, key, value_json, source, trust, created_at, expires_at)
      VALUES (?, ?, ?, ?, ?, ?, ?)
      """,
      (category, key, json.dumps(value, ensure_ascii=True), source, trust, now.isoformat(), expires.isoformat()),
    )
    self.conn.commit()

  def query_memories(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
    self.prune_expired()
    rows = self.conn.execute(
      """
      SELECT category, key, value_json, source, trust, created_at
      FROM memories
      ORDER BY datetime(created_at) DESC
      LIMIT ?
      """,
      (limit,),
    ).fetchall()

    return [
      {
        "category": row["category"],
        "key": row["key"],
        "value": json.loads(row["value_json"]),
        "source": row["source"],
        "trust": row["trust"],
        "created_at": row["created_at"],
      }
      for row in rows
    ]

  def list_by_category(self, category: str, limit: int = 20) -> list[dict[str, Any]]:
    self.prune_expired()
    rows = self.conn.execute(
      """
      SELECT category, key, value_json, source, trust, created_at
      FROM memories
      WHERE category = ?
      ORDER BY datetime(created_at) DESC
      LIMIT ?
      """,
      (category, limit),
    ).fetchall()
    return [
      {
        "category": row["category"],
        "key": row["key"],
        "value": json.loads(row["value_json"]),
        "source": row["source"],
        "trust": row["trust"],
        "created_at": row["created_at"],
      }
      for row in rows
    ]

  def delete_by_key(self, key: str) -> int:
    cursor = self.conn.execute("DELETE FROM memories WHERE key = ?", (key,))
    self.conn.commit()
    return cursor.rowcount

  def prune_expired(self) -> int:
    now = _utc_now().isoformat()
    cursor = self.conn.execute("DELETE FROM memories WHERE expires_at < ?", (now,))
    self.conn.commit()
    return cursor.rowcount
