from __future__ import annotations

from dataclasses import dataclass, field
import tempfile
from pathlib import Path
from typing import Any, Callable

from sarah.config.settings import TtsSettings
from sarah.telemetry.events import EventLogger


class LocalTtsProvider:
  def __init__(self, rate: int = 180) -> None:
    self.rate = rate
    self.engine = None

  def _ensure_engine(self):
    if self.engine is not None:
      return self.engine
    import pyttsx3

    self.engine = pyttsx3.init()
    self.engine.setProperty("rate", self.rate)
    return self.engine

  def speak(self, text: str) -> None:
    engine = self._ensure_engine()
    engine.say(text)
    engine.runAndWait()


class ElevenLabsProvider:
  def __init__(self, settings: TtsSettings) -> None:
    self.settings = settings
    self.api_key = settings.elevenlabs_api_key
    self.voice_id = settings.elevenlabs_voice_id

  def speak(self, text: str) -> None:
    if not self.api_key or not self.voice_id:
      raise RuntimeError("ElevenLabs API key or voice id is missing")

    import requests

    response = requests.post(
      f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}/stream",
      headers={
        "xi-api-key": self.api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
      },
      json={
        "text": text,
        "model_id": self.settings.elevenlabs_model_id,
        "voice_settings": {
          "stability": self.settings.elevenlabs_stability,
          "similarity_boost": self.settings.elevenlabs_similarity_boost,
          "style": self.settings.elevenlabs_style,
          "use_speaker_boost": self.settings.elevenlabs_use_speaker_boost,
        },
      },
      timeout=60,
    )
    response.raise_for_status()

    audio_file = Path(tempfile.gettempdir()) / "sarah_tts.mp3"
    audio_file.write_bytes(response.content)
    try:
      from playsound import playsound
    except Exception as import_error:
      raise RuntimeError("playsound is required for ElevenLabs playback") from import_error
    playsound(str(audio_file), block=True)


@dataclass(slots=True)
class TtsRouter:
  settings: TtsSettings
  event_logger: EventLogger
  local: LocalTtsProvider = field(init=False)
  eleven: ElevenLabsProvider = field(init=False)
  current_provider: str = field(init=False)
  _emotion_rewriter: Callable[[str, dict[str, Any]], str] | None = field(default=None, init=False)
  _speech_context_provider: Callable[[], dict[str, Any]] | None = field(default=None, init=False)
  last_provider_used: str = field(default="", init=False)
  last_error: str = field(default="", init=False)
  _elevenlabs_disabled_reason: str = field(default="", init=False)

  def __post_init__(self) -> None:
    self.local = LocalTtsProvider(rate=self.settings.local_rate)
    self.eleven = ElevenLabsProvider(self.settings)
    self.current_provider = self.settings.provider

  def bind_emotion_rewriter(self, rewriter: Callable[[str, dict[str, Any]], str]) -> None:
    self._emotion_rewriter = rewriter

  def bind_speech_context_provider(self, provider: Callable[[], dict[str, Any]]) -> None:
    self._speech_context_provider = provider

  def switch_provider(self, provider: str) -> str:
    requested = provider.strip().lower()
    if requested not in {"local", "elevenlabs"}:
      return f"Unknown voice provider: {provider}"
    self.current_provider = requested
    self.event_logger.emit("voice_provider_switched", {"provider": requested})
    return f"Switched voice provider to {requested}"

  def speak(self, text: str) -> None:
    self.last_error = ""
    payload = text
    model_supports_tags = "v3" in self.settings.elevenlabs_model_id.lower()
    if (
      self.current_provider == "elevenlabs"
      and self.settings.elevenlabs_use_emotion_tags
      and model_supports_tags
      and self._emotion_rewriter is not None
    ):
      context = self._speech_context_provider() if self._speech_context_provider else {}
      try:
        payload = self._emotion_rewriter(text, context)
      except Exception as error:
        self.event_logger.emit("emotion_rewrite_error", {"error": str(error)})
    try:
      if self.current_provider == "elevenlabs":
        if self._elevenlabs_disabled_reason:
          raise RuntimeError(
            f"ElevenLabs disabled for this session: {self._elevenlabs_disabled_reason}"
          )
        self.eleven.speak(payload)
        self.last_provider_used = "elevenlabs"
      else:
        self.local.speak(payload)
        self.last_provider_used = "local"
    except Exception as error:
      self.last_error = str(error)
      self.event_logger.emit("tts_error", {"provider": self.current_provider, "error": str(error)})
      lower_error = str(error).lower()
      if "402" in lower_error or "payment required" in lower_error:
        self._elevenlabs_disabled_reason = "payment required (402)"
      elif "401" in lower_error or "unauthorized" in lower_error:
        self._elevenlabs_disabled_reason = "unauthorized (401)"
      print(f"[Sarah] ElevenLabs unavailable ({error}). Falling back to local voice.")
      self.local.speak(text)
      self.last_provider_used = "local(fallback)"
