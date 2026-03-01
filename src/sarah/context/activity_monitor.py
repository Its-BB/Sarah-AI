from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import psutil

from sarah.llm.ollama_client import OllamaClient
from sarah.memory.retriever import MemoryRetriever


@dataclass(slots=True)
class ActivityMonitor:
  ollama: OllamaClient
  memory_retriever: MemoryRetriever
  exam_mode: bool = False
  cooldown_minutes: int = 20
  _last_nudge_time: datetime | None = None

  def set_exam_mode(self, enabled: bool) -> str:
    self.exam_mode = enabled
    mode = "enabled" if enabled else "disabled"
    return f"Exam mode {mode}."

  def _foreground_context(self) -> dict[str, Any]:
    title = ""
    process_name = ""
    try:
      import win32gui
      import win32process

      hwnd = win32gui.GetForegroundWindow()
      title = (win32gui.GetWindowText(hwnd) or "").strip()
      _thread_id, pid = win32process.GetWindowThreadProcessId(hwnd)
      if pid:
        process_name = psutil.Process(pid).name()
    except Exception:
      title = ""
      process_name = ""

    return {
      "window_title": title,
      "process_name": process_name,
      "timestamp": datetime.now().isoformat(),
    }

  def _relevant_goals(self) -> list[dict[str, Any]]:
    exam_memories = self.memory_retriever.retrieve("exam study focus productive", limit=6)
    return exam_memories

  def poll(self) -> str | None:
    if not self.exam_mode:
      return None

    now = datetime.now()
    if self._last_nudge_time is not None:
      if now - self._last_nudge_time < timedelta(minutes=self.cooldown_minutes):
        return None

    context = {
      "mode": "exam_mode",
      "foreground": self._foreground_context(),
      "goals": self._relevant_goals(),
    }
    try:
      decision = self.ollama.evaluate_proactive_context(context)
    except Exception:
      return None

    if bool(decision.get("should_nudge")):
      self._last_nudge_time = now
      nudge_text = str(decision.get("nudge_text", "")).strip()
      if nudge_text:
        return nudge_text
    return None
