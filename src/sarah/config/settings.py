from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
from typing import Any

from dotenv import load_dotenv

try:
  import yaml
except Exception:  # pragma: no cover - optional at runtime
  yaml = None


@dataclass(slots=True)
class SttSettings:
  primary: str = "local"
  fallback: str = "cloud"
  cloud_provider: str = "none"
  cloud_api_key: str = ""
  cloud_elevenlabs_api_key: str = ""
  cloud_elevenlabs_model_id: str = "scribe_v1"
  cloud_google_credentials_json: str = ""
  cloud_google_language_code: str = "en-US"
  sample_rate_hz: int = 16000
  frame_ms: int = 30
  max_utterance_seconds: int = 15
  silence_frames_to_stop: int = 20
  model_size: str = "small"
  compute_type: str = "int8"
  text_mode: bool = False
  mic_device_name: str = ""
  listen_timeout_seconds: int = 12


@dataclass(slots=True)
class TtsSettings:
  provider: str = "local"
  elevenlabs_api_key: str = ""
  elevenlabs_voice_id: str = ""
  local_rate: int = 180
  elevenlabs_model_id: str = "eleven_v3"
  elevenlabs_stability: float = 0.35
  elevenlabs_similarity_boost: float = 0.78
  elevenlabs_style: float = 0.7
  elevenlabs_use_speaker_boost: bool = True
  elevenlabs_use_emotion_tags: bool = True


@dataclass(slots=True)
class OllamaSettings:
  base_url: str = "http://127.0.0.1:11434"
  model: str = "llama3.1:8b"


@dataclass(slots=True)
class SafetySettings:
  confirmation_policy: str = "yes_no_high_risk"
  kill_switch_hotkey: str = "ctrl+shift+end"


@dataclass(slots=True)
class MemorySettings:
  db_path: str = "data/memory.sqlite3"
  ttl_days: int = 30


@dataclass(slots=True)
class ContextSettings:
  exam_mode: bool = False


@dataclass(slots=True)
class Settings:
  assistant_name: str = "Sarah"
  assistant_persona: str = (
    "Very playful, energetic, warm, kind, and emotionally present. "
    "Acts like a very close trusted friend while staying respectful."
  )
  profile_path: str = "config/profiles/default.yaml"
  log_level: str = "INFO"
  stt: SttSettings = field(default_factory=SttSettings)
  tts: TtsSettings = field(default_factory=TtsSettings)
  ollama: OllamaSettings = field(default_factory=OllamaSettings)
  safety: SafetySettings = field(default_factory=SafetySettings)
  memory: MemorySettings = field(default_factory=MemorySettings)
  context: ContextSettings = field(default_factory=ContextSettings)


def _read_profile(path: Path) -> dict[str, Any]:
  if not path.exists() or yaml is None:
    return {}
  with path.open("r", encoding="utf-8") as profile_file:
    loaded = yaml.safe_load(profile_file) or {}
    if not isinstance(loaded, dict):
      return {}
    return loaded


def _bool_env(name: str, fallback: bool) -> bool:
  value = os.getenv(name)
  if value is None:
    return fallback
  return value.strip().lower() in {"1", "true", "yes", "on"}


def load_settings(profile_path: str | None = None) -> Settings:
  load_dotenv()
  profile = Path(profile_path or "config/profiles/default.yaml")
  data = _read_profile(profile)

  assistant = data.get("assistant", {})
  stt_cfg = data.get("stt", {})
  tts_cfg = data.get("tts", {})
  safety_cfg = data.get("safety", {})
  context_cfg = data.get("context", {})
  memory_cfg = data.get("memory", {})

  return Settings(
    assistant_name=assistant.get("name", "Sarah"),
    assistant_persona=assistant.get(
      "persona",
      "Very playful, energetic, warm, kind, and emotionally present. "
      "Acts like a very close trusted friend while staying respectful.",
    ),
    profile_path=str(profile),
    log_level=os.getenv("SARAH_LOG_LEVEL", "INFO"),
    stt=SttSettings(
      primary=os.getenv("SARAH_STT_PRIMARY", stt_cfg.get("primary", "local")),
      fallback=os.getenv("SARAH_STT_FALLBACK", stt_cfg.get("fallback", "cloud")),
      cloud_provider=os.getenv("CLOUD_STT_PROVIDER", "none"),
      cloud_api_key=os.getenv("CLOUD_STT_API_KEY", ""),
      cloud_elevenlabs_api_key=os.getenv(
        "CLOUD_STT_ELEVENLABS_API_KEY",
        os.getenv("ELEVENLABS_API_KEY", ""),
      ),
      cloud_elevenlabs_model_id=os.getenv(
        "CLOUD_STT_ELEVENLABS_MODEL_ID",
        stt_cfg.get("cloud_elevenlabs_model_id", "scribe_v1"),
      ),
      cloud_google_credentials_json=os.getenv("CLOUD_STT_GOOGLE_CREDENTIALS_JSON", ""),
      cloud_google_language_code=os.getenv(
        "CLOUD_STT_GOOGLE_LANGUAGE_CODE",
        stt_cfg.get("cloud_google_language_code", "en-US"),
      ),
      sample_rate_hz=int(os.getenv("SARAH_STT_SAMPLE_RATE", stt_cfg.get("sample_rate_hz", 16000))),
      frame_ms=int(os.getenv("SARAH_STT_FRAME_MS", stt_cfg.get("frame_ms", 30))),
      max_utterance_seconds=int(
        os.getenv("SARAH_STT_MAX_UTTERANCE_SECONDS", stt_cfg.get("max_utterance_seconds", 15))
      ),
      silence_frames_to_stop=int(
        os.getenv("SARAH_STT_SILENCE_FRAMES", stt_cfg.get("silence_frames_to_stop", 20))
      ),
      model_size=os.getenv("SARAH_STT_MODEL", stt_cfg.get("model_size", "small")),
      compute_type=os.getenv("SARAH_STT_COMPUTE_TYPE", stt_cfg.get("compute_type", "int8")),
      text_mode=_bool_env("SARAH_TEXT_MODE", stt_cfg.get("text_mode", False)),
      mic_device_name=os.getenv("SARAH_MIC_DEVICE", stt_cfg.get("mic_device_name", "")),
      listen_timeout_seconds=int(
        os.getenv("SARAH_LISTEN_TIMEOUT_SECONDS", stt_cfg.get("listen_timeout_seconds", 12))
      ),
    ),
    tts=TtsSettings(
      provider=os.getenv("SARAH_TTS_PROVIDER", tts_cfg.get("provider", "local")),
      elevenlabs_api_key=os.getenv("ELEVENLABS_API_KEY", ""),
      elevenlabs_voice_id=os.getenv("ELEVENLABS_VOICE_ID", ""),
      local_rate=int(os.getenv("SARAH_LOCAL_TTS_RATE", tts_cfg.get("local_rate", 180))),
      elevenlabs_model_id=os.getenv(
        "ELEVENLABS_MODEL_ID",
        tts_cfg.get("elevenlabs_model_id", "eleven_v3"),
      ),
      elevenlabs_stability=float(
        os.getenv("ELEVENLABS_STABILITY", tts_cfg.get("elevenlabs_stability", 0.35))
      ),
      elevenlabs_similarity_boost=float(
        os.getenv(
          "ELEVENLABS_SIMILARITY_BOOST",
          tts_cfg.get("elevenlabs_similarity_boost", 0.78),
        )
      ),
      elevenlabs_style=float(
        os.getenv("ELEVENLABS_STYLE", tts_cfg.get("elevenlabs_style", 0.7))
      ),
      elevenlabs_use_speaker_boost=_bool_env(
        "ELEVENLABS_SPEAKER_BOOST",
        tts_cfg.get("elevenlabs_use_speaker_boost", True),
      ),
      elevenlabs_use_emotion_tags=_bool_env(
        "ELEVENLABS_USE_EMOTION_TAGS",
        tts_cfg.get("elevenlabs_use_emotion_tags", True),
      ),
    ),
    ollama=OllamaSettings(
      base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
      model=os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
    ),
    safety=SafetySettings(
      confirmation_policy=safety_cfg.get("confirmation_policy", "yes_no_high_risk"),
      kill_switch_hotkey=safety_cfg.get("kill_switch_hotkey", "ctrl+shift+end"),
    ),
    memory=MemorySettings(
      db_path=memory_cfg.get("db_path", "data/memory.sqlite3"),
      ttl_days=int(memory_cfg.get("ttl_days", 30)),
    ),
    context=ContextSettings(
      exam_mode=_bool_env("SARAH_EXAM_MODE", context_cfg.get("exam_mode", False)),
    ),
  )
