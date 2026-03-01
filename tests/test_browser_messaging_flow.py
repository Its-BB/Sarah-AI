from __future__ import annotations

from sarah.config.settings import TtsSettings
from sarah.context.context_builder import ContextBuilder
from sarah.executor.action_runner import ActionRunner
from sarah.llm.confidence import ConfidenceGate
from sarah.llm.grounding import GroundingVerifier
from sarah.memory.retriever import MemoryRetriever
from sarah.memory.store import MemoryStore
from sarah.planner.task_planner import TaskPlanner
from sarah.safety.policy_engine import PolicyEngine
from sarah.telemetry.events import EventLogger
from sarah.tools.registry import ToolRegistry
from sarah.tts.router import TtsRouter


class DummyOllama:
  def generate_plan(
    self,
    prompt: str,
    tool_specs=None,
    evidence=None,
    assistant_persona=None,
    adaptive_profile=None,
  ):
    return {
      "intent": "browser_message",
      "spoken_response": "Executing browser messaging flow.",
      "steps": [
        {
          "tool": "open_browser",
          "args": {"browser": "chromium", "url": "https://instagram.com"},
          "risk": "low",
          "evidence": "user_stated",
        },
        {
          "tool": "send_instagram_message",
          "args": {"browser": "chromium", "target": "first_person", "message": "hello"},
          "risk": "high",
          "evidence": "user_stated",
        },
      ],
    }


def test_instagram_message_requires_confirmation(monkeypatch, tmp_path):
  monkeypatch.setattr("sarah.safety.policy_engine.ask_yes_no", lambda _question: True)

  store = MemoryStore(str(tmp_path / "memory.sqlite3"))
  registry = ToolRegistry(memory_store=store)
  registry.register("open_browser", lambda _args: {"status": "ok", "message": "browser opened"})
  registry.register(
    "send_instagram_message",
    lambda _args: {"status": "ok", "message": "instagram message sent"},
  )
  logger = EventLogger(log_path=str(tmp_path / "events.jsonl"))
  runner = ActionRunner(registry, PolicyEngine(), logger)
  tts = TtsRouter(TtsSettings(), logger)
  runner.bind_voice_switch_handler(tts.switch_provider)

  planner = TaskPlanner(
    ollama=DummyOllama(),
    context_builder=ContextBuilder(MemoryRetriever(store), "playful close friend"),
    grounding=GroundingVerifier(),
    confidence_gate=ConfidenceGate(),
  )

  plan = planner.build_plan("open my instagram in opera gx and message the first person")
  result = runner.run_plan(plan)
  assert len(result["results"]) == 2
  assert all(entry["status"] == "ok" for entry in result["results"])
