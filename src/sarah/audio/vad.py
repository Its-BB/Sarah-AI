from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


@dataclass(slots=True)
class VoiceActivityDetector:
  aggressiveness: int = 2
  sample_rate_hz: int = 16000
  frame_ms: int = 30
  _vad: object | None = field(default=None, init=False, repr=False)

  def __post_init__(self) -> None:
    try:
      import webrtcvad
    except Exception:
      self._vad = None
      return
    self._vad = webrtcvad.Vad()
    self._vad.set_mode(self.aggressiveness)

  def detect(self, frames: Iterable[bytes]) -> bool:
    if self._vad is None:
      return any(bool(frame) for frame in frames)
    for frame in frames:
      if self.is_speech(frame):
        return True
    return False

  def is_speech(self, frame: bytes) -> bool:
    if self._vad is None:
      return bool(frame)
    if not frame:
      return False
    try:
      return bool(self._vad.is_speech(frame, self.sample_rate_hz))
    except Exception:
      return False
