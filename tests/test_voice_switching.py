from __future__ import annotations

from sarah.config.settings import TtsSettings
from sarah.telemetry.events import EventLogger
from sarah.tts.router import TtsRouter


def test_voice_switching_runtime(tmp_path):
  logger = EventLogger(log_path=str(tmp_path / "events.jsonl"))
  router = TtsRouter(
    settings=TtsSettings(provider="local", elevenlabs_api_key="", elevenlabs_voice_id=""),
    event_logger=logger,
  )
  assert router.current_provider == "local"
  message = router.switch_provider("elevenlabs")
  assert "elevenlabs" in message
  assert router.current_provider == "elevenlabs"
