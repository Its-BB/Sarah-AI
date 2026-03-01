from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from queue import Empty, Queue
import time
from typing import Deque

from sarah.audio.vad import VoiceActivityDetector
from sarah.config.settings import SttSettings


@dataclass(slots=True)
class AudioCapture:
  settings: SttSettings
  vad: VoiceActivityDetector = field(init=False)
  _frame_queue: Queue[bytes] = field(default_factory=Queue, init=False)

  def __post_init__(self) -> None:
    self.vad = VoiceActivityDetector(
      sample_rate_hz=self.settings.sample_rate_hz,
      frame_ms=self.settings.frame_ms,
    )

  @property
  def frame_size(self) -> int:
    samples_per_frame = int(self.settings.sample_rate_hz * self.settings.frame_ms / 1000)
    return samples_per_frame * 2  # 16-bit mono PCM

  def _input_callback(self, indata, frames, time, status) -> None:  # type: ignore[no-untyped-def]
    if status:
      return
    self._frame_queue.put(bytes(indata))

  def _resolve_input_device(self, sounddevice_module):
    wanted = self.settings.mic_device_name.strip().lower()
    if not wanted:
      return None
    try:
      devices = sounddevice_module.query_devices()
    except Exception:
      return None
    for index, device in enumerate(devices):
      name = str(device.get("name", "")).lower()
      max_input_channels = int(device.get("max_input_channels", 0))
      if wanted in name and max_input_channels > 0:
        return index
    return None

  def read_frames(self) -> list[bytes]:
    if self.settings.text_mode:
      text = input("You> ").strip()
      if not text:
        return []
      return [text.encode("utf-8")]

    import sounddevice as sd

    speech_started = False
    silence_count = 0
    utterance: list[bytes] = []
    max_frames = int((self.settings.max_utterance_seconds * 1000) / self.settings.frame_ms)
    prebuffer: Deque[bytes] = deque(maxlen=8)
    start_time = time.time()
    device_index = self._resolve_input_device(sd)

    with sd.RawInputStream(
      samplerate=self.settings.sample_rate_hz,
      channels=1,
      dtype="int16",
      blocksize=int(self.frame_size / 2),
      callback=self._input_callback,
      device=device_index,
    ):
      while len(utterance) < max_frames:
        if (not speech_started) and (time.time() - start_time > self.settings.listen_timeout_seconds):
          return []
        try:
          frame = self._frame_queue.get(timeout=0.4)
        except Empty:
          continue

        if len(frame) != self.frame_size:
          continue

        is_speech = self.vad.is_speech(frame)
        if not speech_started:
          prebuffer.append(frame)
          if is_speech:
            speech_started = True
            utterance.extend(prebuffer)
            prebuffer.clear()
          continue

        utterance.append(frame)
        if is_speech:
          silence_count = 0
        else:
          silence_count += 1
          if silence_count >= self.settings.silence_frames_to_stop:
            break

    return utterance

  def read_utterance(self) -> str:
    frames = self.read_frames()
    if self.settings.text_mode:
      return b"".join(frames).decode("utf-8", errors="ignore")
    if not self.vad.detect(frames):
      return ""
    return ""
