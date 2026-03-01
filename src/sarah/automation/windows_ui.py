from __future__ import annotations

import subprocess

import psutil


class WindowsUiAutomation:
  def _is_valid_app_name(self, app_name: str) -> bool:
    return bool(app_name.strip())

  def open_app(self, app_name: str) -> dict[str, str]:
    if not self._is_valid_app_name(app_name):
      return {"status": "error", "message": "Invalid app name"}
    try:
      # Use shell app resolution instead of fixed alias maps.
      subprocess.Popen(["powershell", "-NoProfile", "-Command", f"Start-Process '{app_name}'"])
      return {"status": "ok", "message": f"Opened app: {app_name}"}
    except Exception:
      return {"status": "error", "message": f"Could not open app: {app_name}"}

  def close_app(self, app_name: str) -> dict[str, str]:
    if not self._is_valid_app_name(app_name):
      return {"status": "error", "message": "Invalid app name"}

    app_name_lower = app_name.lower()
    closed = 0
    for process in psutil.process_iter(attrs=["name"]):
      try:
        process_name = (process.info.get("name") or "").lower()
      except (psutil.NoSuchProcess, psutil.AccessDenied):
        continue
      if app_name_lower in process_name:
        try:
          process.terminate()
          closed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
          continue
    if closed == 0:
      return {"status": "error", "message": f"No running process matched: {app_name}"}
    return {"status": "ok", "message": f"Closed {closed} process(es) for: {app_name}"}
