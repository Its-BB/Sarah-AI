from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any
from uuid import uuid4


def _utc_now() -> str:
  return datetime.now(tz=timezone.utc).isoformat()


@dataclass(slots=True)
class AuditEvent:
  event_type: str
  payload: dict[str, Any]
  trace_id: str = field(default_factory=lambda: str(uuid4()))
  created_at: str = field(default_factory=_utc_now)


class EventLogger:
  def __init__(self, log_path: str = "data/logs/events.jsonl", log_level: str = "INFO") -> None:
    self.log_path = Path(log_path)
    self.log_path.parent.mkdir(parents=True, exist_ok=True)
    self._logger = logging.getLogger("sarah")
    if not self._logger.handlers:
      handler = logging.StreamHandler()
      formatter = logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s")
      handler.setFormatter(formatter)
      self._logger.addHandler(handler)
    self._logger.setLevel(log_level.upper())

  def emit(self, event_type: str, payload: dict[str, Any]) -> str:
    event = AuditEvent(event_type=event_type, payload=payload)
    with self.log_path.open("a", encoding="utf-8") as output_file:
      output_file.write(json.dumps(asdict(event), ensure_ascii=True) + "\n")
    self._logger.info("%s | trace=%s", event_type, event.trace_id)
    return event.trace_id
