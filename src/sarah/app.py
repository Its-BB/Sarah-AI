from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sarah.config.settings import Settings
from sarah.context.activity_monitor import ActivityMonitor
from sarah.context.context_builder import ContextBuilder
from sarah.executor.action_runner import ActionRunner
from sarah.llm.confidence import ConfidenceGate
from sarah.llm.grounding import GroundingVerifier
from sarah.llm.ollama_client import OllamaClient
from sarah.memory.retriever import MemoryRetriever
from sarah.memory.store import MemoryStore
from sarah.planner.task_planner import TaskPlanner
from sarah.safety.policy_engine import PolicyEngine
from sarah.safety.kill_switch import KillSwitch
from sarah.stt.router import SttRouter
from sarah.telemetry.events import EventLogger
from sarah.tools.registry import ToolRegistry
from sarah.tts.router import TtsRouter


@dataclass
class SarahApp:
  settings: Settings

  def __post_init__(self) -> None:
    self.event_logger = EventLogger(log_level=self.settings.log_level)
    self.memory_store = MemoryStore(self.settings.memory.db_path, ttl_days=self.settings.memory.ttl_days)
    self.memory_retriever = MemoryRetriever(self.memory_store)
    self.context_builder = ContextBuilder(self.memory_retriever, self.settings.assistant_persona)
    self.ollama = OllamaClient(self.settings.ollama.base_url, self.settings.ollama.model)
    self.grounding = GroundingVerifier()
    self.confidence_gate = ConfidenceGate()
    self.tool_registry = ToolRegistry(memory_store=self.memory_store)
    self.policy = PolicyEngine()
    self.kill_switch = KillSwitch()
    self.runner = ActionRunner(self.tool_registry, self.policy, self.event_logger)
    self.planner = TaskPlanner(
      self.ollama,
      self.context_builder,
      self.grounding,
      self.confidence_gate,
      tool_specs_provider=self.tool_registry.tool_specs,
    )
    self.stt = SttRouter(self.settings.stt)
    self.tts = TtsRouter(self.settings.tts, event_logger=self.event_logger)
    self.runner.bind_voice_switch_handler(self.tts.switch_provider)
    self.tts.bind_emotion_rewriter(self._emotion_rewriter)
    self.tts.bind_speech_context_provider(self._speech_context)
    self.activity_monitor = ActivityMonitor(
      ollama=self.ollama,
      memory_retriever=self.memory_retriever,
      exam_mode=self.settings.context.exam_mode,
    )
    self.tool_registry.bind_exam_mode_handler(self.activity_monitor.set_exam_mode)
    self._last_adaptive_profile: dict[str, Any] = {}
    self.input_mode = "text" if self.settings.stt.text_mode else "voice"

  def run(self) -> None:
    self._print_mode_help()
    while True:
      proactive_prompt = self.activity_monitor.poll()
      if proactive_prompt:
        self._print_state("Understanding proactive context...")
        response = self._process_input(proactive_prompt, source="proactive")
        print(f"[Sarah] About to say: {response}")
        self._print_state("Responding...")
        self.tts.speak(response)

      self._print_state("Listening...")
      utterance = self._capture_utterance()
      if not utterance:
        self._print_state("No speech detected. Still listening...")
        continue
      if self.stt.last_provider_used:
        print(f"[Sarah] STT provider used: {self.stt.last_provider_used}")
      if self.stt.last_error:
        print(f"[Sarah] STT note: previous attempt issue -> {self.stt.last_error}")
      print(f"[Sarah] Heard: {utterance}")
      maybe_control = self._handle_runtime_command(utterance)
      if maybe_control is not None:
        if maybe_control == "__exit__":
          print("Sarah shutting down.")
          return
        if maybe_control:
          self.tts.speak(maybe_control)
        continue

      if utterance.strip().lower() in {"exit", "quit"}:
        print("Sarah shutting down.")
        return
      if utterance.strip().lower() in {"pause listening", "stop listening"}:
        self.tts.speak(self.kill_switch.disable())
        continue
      if utterance.strip().lower() in {"resume listening", "start listening"}:
        self.tts.speak(self.kill_switch.enable())
        continue
      if not self.kill_switch.enabled:
        continue
      self._print_state("Understanding...")
      response = self._process_input(utterance, source="user")
      print(f"[Sarah] About to say: {response}")
      self._print_state("Responding...")
      self.tts.speak(response)
      if self.tts.last_provider_used:
        print(f"[Sarah] TTS provider used: {self.tts.last_provider_used}")

  def _capture_utterance(self) -> str:
    if self.input_mode != "hybrid":
      self.settings.stt.text_mode = self.input_mode == "text"
      return self.stt.capture_text()

    typed = input("You (type or /listen)> ").strip()
    if typed.lower() == "/listen":
      previous_mode = self.settings.stt.text_mode
      self.settings.stt.text_mode = False
      try:
        self._print_state("Voice capture...")
        voice_text = self.stt.capture_text().strip()
      finally:
        self.settings.stt.text_mode = previous_mode
      if voice_text:
        print(f"You (voice)> {voice_text}")
      return voice_text
    return typed

  def _process_input(self, utterance: str, source: str) -> str:
    self.event_logger.emit("utterance_received", {"source": source, "utterance": utterance})
    feedback_response = self._handle_feedback_command(utterance)
    if feedback_response is not None:
      return feedback_response

    context_packet = self.context_builder.build(utterance)
    self._last_adaptive_profile = context_packet.adaptive_profile
    plan = self.planner.build_plan(utterance, context_packet=context_packet)
    execution = self.runner.run_plan(plan)
    confidence = float(plan.get("confidence", 1.0))
    corrected_response = self.ollama.self_correct_response(
      text=execution["spoken_response"],
      confidence=confidence,
      assistant_persona=self.settings.assistant_persona,
      adaptive_profile=self._last_adaptive_profile,
    )
    execution["spoken_response"] = corrected_response
    self.memory_store.store_event(
      category="episodic",
      key="last_execution",
      value={"utterance": utterance, "execution": execution},
      source="runtime",
    )
    return execution["spoken_response"]

  def _speech_context(self) -> dict[str, Any]:
    return {
      "assistant_name": self.settings.assistant_name,
      "assistant_persona": self.settings.assistant_persona,
      "adaptive_profile": self._last_adaptive_profile,
    }

  def _emotion_rewriter(self, text: str, context: dict[str, Any]) -> str:
    return self.ollama.rewrite_for_emotion_tags(
      text=text,
      assistant_persona=str(context.get("assistant_persona", self.settings.assistant_persona)),
      adaptive_profile=context.get("adaptive_profile", {}),
    )

  def _handle_feedback_command(self, utterance: str) -> str | None:
    lowered = utterance.strip().lower()
    feedback_map = {
      "that tone was too much": "calmer",
      "be calmer": "calmer",
      "be more calm": "calmer",
      "be less playful": "less_playful",
      "be more playful": "more_playful",
      "be more energetic": "more_energetic",
      "be less energetic": "less_energetic",
    }
    matched = next((value for key, value in feedback_map.items() if key in lowered), None)
    if matched is None:
      return None

    self.memory_store.store_event(
      category="preference",
      key="tone_preference",
      value={"mode": matched, "raw_feedback": utterance},
      source="user_feedback",
      trust=1.0,
    )
    return f"Got it. I will adapt my tone to be {matched.replace('_', ' ')}."

  def _print_state(self, label: str) -> None:
    print(f"[Sarah] {label}")

  def _set_input_mode(self, mode: str) -> str:
    normalized = mode.strip().lower()
    if normalized not in {"text", "voice", "hybrid"}:
      return "Unknown mode. Use: text, voice, or hybrid."
    self.input_mode = normalized
    if normalized == "voice":
      self.settings.stt.text_mode = False
    elif normalized == "text":
      self.settings.stt.text_mode = True
    else:
      self.settings.stt.text_mode = True
    return f"Input mode switched to {normalized}."

  def _handle_runtime_command(self, utterance: str) -> str | None:
    lowered = utterance.strip().lower()
    if lowered in {"exit", "quit"}:
      return "__exit__"
    if lowered in {"mode text", "switch to text mode", "text mode"}:
      return self._set_input_mode("text")
    if lowered in {"mode voice", "switch to voice mode", "voice mode"}:
      return self._set_input_mode("voice")
    if lowered in {"mode hybrid", "switch to hybrid mode", "hybrid mode"}:
      return self._set_input_mode("hybrid")
    if lowered.startswith("/say "):
      phrase = utterance[5:].strip()
      if phrase:
        self.tts.speak(phrase)
        return "Spoke your text."
      return "Nothing to speak."
    return None

  def _print_mode_help(self) -> None:
    print("Sarah is running.")
    print(
      f"- STT primary={self.settings.stt.primary}, fallback={self.settings.stt.fallback}, "
      f"cloud_provider={self.settings.stt.cloud_provider}"
    )
    print(f"- TTS provider={self.tts.current_provider}")
    if self.settings.stt.mic_device_name:
      print(f"- Preferred mic contains: {self.settings.stt.mic_device_name}")
    print("- Runtime mode commands: 'mode text', 'mode voice', 'mode hybrid'")
    print("- In hybrid mode, type /listen to capture one voice utterance")
    print("- Type or say 'exit' to quit")
