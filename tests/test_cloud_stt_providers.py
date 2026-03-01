from __future__ import annotations

import pytest

from sarah.config.settings import SttSettings
from sarah.stt.router import CloudSttProvider


def test_cloud_stt_dispatches_deepgram(monkeypatch):
  provider = CloudSttProvider(SttSettings(cloud_provider="deepgram", cloud_api_key="x"))
  monkeypatch.setattr(provider, "_transcribe_deepgram", lambda _pcm: "deepgram text")
  result = provider.transcribe_pcm(b"pcm")
  assert result == "deepgram text"


def test_cloud_stt_dispatches_google(monkeypatch):
  settings = SttSettings(
    cloud_provider="google",
    cloud_google_credentials_json="credentials.json",
    cloud_google_language_code="en-US",
  )
  provider = CloudSttProvider(settings)
  monkeypatch.setattr(provider, "_transcribe_google", lambda _pcm: "google text")
  result = provider.transcribe_pcm(b"pcm")
  assert result == "google text"


def test_cloud_stt_dispatches_elevenlabs(monkeypatch):
  settings = SttSettings(
    cloud_provider="elevenlabs",
    cloud_elevenlabs_api_key="x",
    cloud_elevenlabs_model_id="scribe_v1",
  )
  provider = CloudSttProvider(settings)
  monkeypatch.setattr(provider, "_transcribe_elevenlabs", lambda _pcm: "eleven text")
  result = provider.transcribe_pcm(b"pcm")
  assert result == "eleven text"


def test_cloud_stt_rejects_unsupported_provider():
  provider = CloudSttProvider(SttSettings(cloud_provider="some_new_vendor"))
  with pytest.raises(RuntimeError):
    provider.transcribe_pcm(b"pcm")
