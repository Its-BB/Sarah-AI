from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class KillSwitch:
  enabled: bool = True

  def disable(self) -> str:
    self.enabled = False
    return "Listening paused. Say 'resume listening' when you want me back."

  def enable(self) -> str:
    self.enabled = True
    return "Listening resumed."
