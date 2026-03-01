from __future__ import annotations

from typing import Any, Callable

from sarah.automation.browser_playwright import BrowserAutomation
from sarah.automation.windows_ui import WindowsUiAutomation
from sarah.memory.store import MemoryStore


ToolHandler = Callable[[dict[str, Any]], dict[str, Any]]


class ToolRegistry:
  def __init__(self, memory_store: MemoryStore | None = None) -> None:
    self.windows = WindowsUiAutomation()
    self.browser = BrowserAutomation()
    self.memory_store = memory_store
    self._handlers: dict[str, ToolHandler] = {
      "open_app": self._open_app,
      "close_app": self._close_app,
      "open_browser": self._open_browser,
      "send_instagram_message": self._send_instagram_message,
      "remember_note": self._remember_note,
      "list_memories": self._list_memories,
      "delete_memory": self._delete_memory,
      "set_exam_mode": self._set_exam_mode,
    }
    self._set_exam_mode_handler = None

  def register(self, name: str, handler: ToolHandler) -> None:
    self._handlers[name] = handler

  def bind_exam_mode_handler(self, handler: Callable[[bool], str]) -> None:
    self._set_exam_mode_handler = handler

  def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name not in self._handlers:
      return {"status": "error", "message": f"Unknown tool '{name}'"}
    return self._handlers[name](args)

  def verify_execution(
    self,
    name: str,
    args: dict[str, Any],
    result: dict[str, Any],
  ) -> dict[str, Any]:
    if result.get("status") != "ok":
      return {"verified": False, "message": str(result.get("message", "execution failed"))}

    if name in {"open_app", "close_app", "open_browser", "send_instagram_message"}:
      message = str(result.get("message", "")).lower()
      looks_good = any(token in message for token in {"opened", "closed", "sent"})
      return {"verified": looks_good, "message": result.get("message", "")}

    if name == "remember_note":
      key = str(args.get("key", ""))
      if self.memory_store is None:
        return {"verified": False, "message": "Memory store unavailable"}
      matched = self.memory_store.query_memories(key, limit=5)
      return {"verified": len(matched) > 0, "message": "memory lookup verification"}

    if name == "delete_memory":
      key = str(args.get("key", ""))
      if self.memory_store is None:
        return {"verified": False, "message": "Memory store unavailable"}
      matched = self.memory_store.query_memories(key, limit=3)
      return {"verified": len(matched) == 0, "message": "memory deletion verification"}

    if name in {"list_memories", "set_exam_mode", "switch_voice"}:
      return {"verified": True, "message": "tool returned success"}

    return {"verified": True, "message": "generic verification passed"}

  def tool_specs(self) -> list[dict[str, Any]]:
    return [
      {
        "name": "open_app",
        "description": "Open an installed desktop app/process by name.",
        "args_schema": {"app_name": "string"},
        "risk": "low",
      },
      {
        "name": "close_app",
        "description": "Close running app/processes by fuzzy name match.",
        "args_schema": {"app_name": "string"},
        "risk": "medium",
      },
      {
        "name": "open_browser",
        "description": "Open URL in specified browser.",
        "args_schema": {"browser": "string", "url": "string"},
        "risk": "low",
      },
      {
        "name": "send_instagram_message",
        "description": "Send a direct message on Instagram.",
        "args_schema": {"target": "string", "message": "string", "browser": "string"},
        "risk": "high",
      },
      {
        "name": "switch_voice",
        "description": "Switch TTS provider between local and elevenlabs.",
        "args_schema": {"provider": "string"},
        "risk": "low",
      },
      {
        "name": "remember_note",
        "description": "Store user preference/goal in memory.",
        "args_schema": {"key": "string", "text": "string"},
        "risk": "low",
      },
      {
        "name": "list_memories",
        "description": "Read memories by category.",
        "args_schema": {"category": "string"},
        "risk": "low",
      },
      {
        "name": "delete_memory",
        "description": "Delete memories by key.",
        "args_schema": {"key": "string"},
        "risk": "high",
      },
      {
        "name": "set_exam_mode",
        "description": "Enable or disable exam mode.",
        "args_schema": {"enabled": "boolean"},
        "risk": "low",
      },
    ]

  def _open_app(self, args: dict[str, Any]) -> dict[str, Any]:
    return self.windows.open_app(str(args.get("app_name", "")))

  def _close_app(self, args: dict[str, Any]) -> dict[str, Any]:
    return self.windows.close_app(str(args.get("app_name", "")))

  def _open_browser(self, args: dict[str, Any]) -> dict[str, Any]:
    browser = str(args.get("browser", "chromium"))
    url = str(args.get("url", "about:blank"))
    return self.browser.open_url(browser, url)

  def _send_instagram_message(self, args: dict[str, Any]) -> dict[str, Any]:
    target = str(args.get("target", ""))
    message = str(args.get("message", ""))
    browser = str(args.get("browser", "chromium"))
    return self.browser.send_instagram_message(target, message, browser=browser)

  def _remember_note(self, args: dict[str, Any]) -> dict[str, Any]:
    if self.memory_store is None:
      return {"status": "error", "message": "Memory store unavailable"}
    key = str(args.get("key", "note"))
    value = {"text": str(args.get("text", ""))}
    self.memory_store.store_event(category="preference", key=key, value=value, source="user", trust=1.0)
    return {"status": "ok", "message": f"Saved memory '{key}'"}

  def _list_memories(self, args: dict[str, Any]) -> dict[str, Any]:
    if self.memory_store is None:
      return {"status": "error", "message": "Memory store unavailable"}
    category = str(args.get("category", "preference"))
    items = self.memory_store.list_by_category(category=category, limit=10)
    return {"status": "ok", "items": items}

  def _delete_memory(self, args: dict[str, Any]) -> dict[str, Any]:
    if self.memory_store is None:
      return {"status": "error", "message": "Memory store unavailable"}
    key = str(args.get("key", ""))
    deleted = self.memory_store.delete_by_key(key)
    return {"status": "ok", "message": f"Deleted {deleted} entries for key '{key}'"}

  def _set_exam_mode(self, args: dict[str, Any]) -> dict[str, Any]:
    if self._set_exam_mode_handler is None:
      return {"status": "error", "message": "Exam mode handler unavailable"}
    enabled = bool(args.get("enabled", False))
    message = self._set_exam_mode_handler(enabled)
    return {"status": "ok", "message": message}
