from __future__ import annotations

from sarah.app import SarahApp
from sarah.config.settings import (
  ContextSettings,
  MemorySettings,
  OllamaSettings,
  SafetySettings,
  Settings,
  SttSettings,
  TtsSettings,
)


def _build_settings(tmp_path) -> Settings:
  return Settings(
    assistant_name="Sarah",
    assistant_persona="playful close friend",
    profile_path="config/profiles/default.yaml",
    log_level="INFO",
    stt=SttSettings(text_mode=True),
    tts=TtsSettings(provider="local"),
    ollama=OllamaSettings(base_url="http://127.0.0.1:11434", model="llama3.1:8b"),
    safety=SafetySettings(),
    memory=MemorySettings(db_path=str(tmp_path / "memory.sqlite3"), ttl_days=30),
    context=ContextSettings(exam_mode=False),
  )


def test_feedback_command_persists_tone_preference(tmp_path):
  app = SarahApp(_build_settings(tmp_path))
  response = app._handle_feedback_command("that tone was too much")
  assert response is not None
  assert "calmer" in response
  memories = app.memory_store.query_memories("tone_preference", limit=5)
  assert any(memory["key"] == "tone_preference" for memory in memories)


def test_self_correction_runs_when_confidence_low(monkeypatch, tmp_path):
  app = SarahApp(_build_settings(tmp_path))

  monkeypatch.setattr(
    type(app.planner),
    "build_plan",
    lambda self, utterance, context_packet=None: {
      "intent": "test",
      "spoken_response": "original response",
      "steps": [],
      "confidence": 0.2,
    },
  )
  monkeypatch.setattr(
    type(app.runner),
    "run_plan",
    lambda self, plan: {"spoken_response": "unsafe certainty", "results": []},
  )
  monkeypatch.setattr(
    app.ollama,
    "self_correct_response",
    lambda text, confidence, assistant_persona, adaptive_profile=None: "corrected response",
  )

  result = app._process_input("do something uncertain", source="user")
  assert result == "corrected response"
