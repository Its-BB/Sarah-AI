from __future__ import annotations

from io import BytesIO
from dataclasses import dataclass, field
import wave

from sarah.audio.capture import AudioCapture
from sarah.config.settings import SttSettings


class LocalSttProvider:
  def __init__(self, settings: SttSettings) -> None:
    self.settings = settings
    self._model = None

  def _ensure_model(self):
    if self._model is not None:
      return self._model
    from faster_whisper import WhisperModel

    self._model = WhisperModel(
      self.settings.model_size,
      device="cpu",
      compute_type=self.settings.compute_type,
    )
    return self._model

  def transcribe_pcm(self, pcm_bytes: bytes) -> str:
    import numpy as np

    model = self._ensure_model()
    audio_np = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    segments, _info = model.transcribe(audio_np, beam_size=5, vad_filter=True)
    text = " ".join(segment.text.strip() for segment in segments).strip()
    return text


class CloudSttProvider:
  def __init__(self, settings: SttSettings) -> None:
    self.settings = settings
    self.provider = settings.cloud_provider
    self.api_key = settings.cloud_api_key

  def _pcm_to_wav(self, pcm_bytes: bytes) -> bytes:
    buffer = BytesIO()
    with wave.open(buffer, "wb") as wav_file:
      wav_file.setnchannels(1)
      wav_file.setsampwidth(2)
      wav_file.setframerate(self.settings.sample_rate_hz)
      wav_file.writeframes(pcm_bytes)
    buffer.seek(0)
    return buffer.read()

  def transcribe_pcm(self, pcm_bytes: bytes) -> str:
    provider = self.provider.strip().lower()
    if provider == "deepgram":
      return self._transcribe_deepgram(pcm_bytes)
    if provider == "elevenlabs":
      return self._transcribe_elevenlabs(pcm_bytes)
    if provider == "google":
      return self._transcribe_google(pcm_bytes)
    if provider in {"none", ""}:
      raise RuntimeError("Cloud STT provider is not configured")
    raise RuntimeError(f"Unsupported cloud provider '{self.provider}'")

  def _transcribe_deepgram(self, pcm_bytes: bytes) -> str:
    if not self.api_key:
      raise RuntimeError("Missing cloud STT API key for Deepgram")

    import requests

    wav_audio = self._pcm_to_wav(pcm_bytes)
    response = requests.post(
      (
        "https://api.deepgram.com/v1/listen"
        "?model=nova-2&smart_format=true&punctuate=true&language=en-US"
      ),
      headers={
        "Authorization": f"Token {self.api_key}",
        "Content-Type": "audio/wav",
      },
      data=wav_audio,
      timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    alternatives = payload.get("results", {}).get("channels", [{}])[0].get("alternatives", [{}])
    return str(alternatives[0].get("transcript", "")).strip()

  def _transcribe_google(self, pcm_bytes: bytes) -> str:
    credentials_json = self.settings.cloud_google_credentials_json.strip()
    if not credentials_json:
      raise RuntimeError("Missing CLOUD_STT_GOOGLE_CREDENTIALS_JSON for Google STT")

    from google.cloud import speech

    client = speech.SpeechClient.from_service_account_json(credentials_json)
    audio = speech.RecognitionAudio(content=pcm_bytes)
    config = speech.RecognitionConfig(
      encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
      sample_rate_hertz=self.settings.sample_rate_hz,
      language_code=self.settings.cloud_google_language_code or "en-US",
      enable_automatic_punctuation=True,
      model="latest_long",
    )
    response = client.recognize(config=config, audio=audio)
    transcripts = [result.alternatives[0].transcript for result in response.results if result.alternatives]
    return " ".join(item.strip() for item in transcripts if item.strip()).strip()

  def _transcribe_elevenlabs(self, pcm_bytes: bytes) -> str:
    api_key = (
      self.settings.cloud_elevenlabs_api_key.strip()
      or self.api_key.strip()
    )
    if not api_key:
      raise RuntimeError("Missing ElevenLabs STT API key")

    import requests

    wav_audio = self._pcm_to_wav(pcm_bytes)
    response = requests.post(
      "https://api.elevenlabs.io/v1/speech-to-text",
      headers={
        "xi-api-key": api_key,
      },
      files={
        "file": ("audio.wav", wav_audio, "audio/wav"),
      },
      data={
        "model_id": self.settings.cloud_elevenlabs_model_id or "scribe_v1",
      },
      timeout=45,
    )
    response.raise_for_status()
    payload = response.json()
    text = str(payload.get("text", "")).strip()
    if text:
      return text
    alternatives = payload.get("results", {}).get("channels", [{}])[0].get("alternatives", [{}])
    return str(alternatives[0].get("transcript", "")).strip()

@dataclass(slots=True)
class SttRouter:
  settings: SttSettings
  capture: AudioCapture = field(init=False)
  local: LocalSttProvider = field(init=False)
  cloud: CloudSttProvider = field(init=False)
  last_provider_used: str = field(default="", init=False)
  last_error: str = field(default="", init=False)

  def __post_init__(self) -> None:
    self.capture = AudioCapture(self.settings)
    self.local = LocalSttProvider(self.settings)
    self.cloud = CloudSttProvider(self.settings)

  def capture_text(self) -> str:
    self.last_error = ""
    if self.settings.text_mode:
      raw = self.capture.read_utterance()
      if not raw:
        return ""
      self.last_provider_used = "text"
      return raw

    frames = self.capture.read_frames()
    if not frames:
      return ""
    pcm_bytes = b"".join(frames)

    try:
      if self.settings.primary == "local":
        text = self.local.transcribe_pcm(pcm_bytes)
        self.last_provider_used = "local"
        return text
      text = self.cloud.transcribe_pcm(pcm_bytes)
      self.last_provider_used = f"cloud:{self.settings.cloud_provider}"
      return text
    except Exception as error:
      self.last_error = str(error)
      if self.settings.fallback == "cloud":
        text = self.cloud.transcribe_pcm(pcm_bytes)
        self.last_provider_used = f"cloud:{self.settings.cloud_provider}(fallback)"
        return text
      text = self.local.transcribe_pcm(pcm_bytes)
      self.last_provider_used = "local(fallback)"
      return text
