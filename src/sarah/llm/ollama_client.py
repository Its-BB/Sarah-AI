from __future__ import annotations

import json
import re
from typing import Any

import requests


class OllamaClient:
  def __init__(self, base_url: str, model: str) -> None:
    self.base_url = base_url.rstrip("/")
    self.model = model

  def generate_plan(
    self,
    prompt: str,
    tool_specs: list[dict[str, Any]] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    assistant_persona: str | None = None,
    adaptive_profile: dict[str, Any] | None = None,
  ) -> dict[str, Any]:
    response = requests.post(
      f"{self.base_url}/api/generate",
      json={
        "model": self.model,
        "prompt": self._instruction_prompt(
          prompt,
          tool_specs=tool_specs,
          evidence=evidence,
          assistant_persona=assistant_persona,
          adaptive_profile=adaptive_profile,
        ),
        "stream": False,
      },
      timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    text = payload.get("response", "").strip()
    return self._parse_json_or_fallback(text, prompt)

  def evaluate_proactive_context(self, context: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(
      f"{self.base_url}/api/generate",
      json={
        "model": self.model,
        "prompt": self._proactive_prompt(context),
        "stream": False,
      },
      timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    text = payload.get("response", "").strip()
    parsed = self._parse_json_or_fallback(text, "proactive_context")
    if "should_nudge" not in parsed:
      parsed["should_nudge"] = False
    if "nudge_text" not in parsed:
      parsed["nudge_text"] = ""
    if "reason" not in parsed:
      parsed["reason"] = "unavailable"
    return parsed

  def generate_conversation_reply(
    self,
    user_prompt: str,
    assistant_persona: str,
    adaptive_profile: dict[str, Any] | None = None,
  ) -> str:
    response = requests.post(
      f"{self.base_url}/api/generate",
      json={
        "model": self.model,
        "prompt": (
          "You are Sarah, a close-friend style assistant.\n"
          "Reply naturally, warmly, and conversationally in 1-3 short sentences.\n"
          "Do not output JSON.\n"
          f"Persona: {assistant_persona}\n"
          f"Adaptive profile: {json.dumps(adaptive_profile or {}, ensure_ascii=True)}\n"
          f"User said: {user_prompt}"
        ),
        "stream": False,
      },
      timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    text = str(payload.get("response", "")).strip()
    return text

  def _instruction_prompt(
    self,
    user_prompt: str,
    tool_specs: list[dict[str, Any]] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    assistant_persona: str | None = None,
    adaptive_profile: dict[str, Any] | None = None,
  ) -> str:
    tools_json = json.dumps(tool_specs or [], ensure_ascii=True)
    evidence_json = json.dumps(evidence or [], ensure_ascii=True)
    profile_json = json.dumps(adaptive_profile or {}, ensure_ascii=True)
    persona = assistant_persona or "Helpful, warm, adaptive assistant."
    return (
      "You are Sarah planner. Return strict JSON only.\n"
      "Schema:\n"
      "{"
      "\"intent\":\"string\","
      "\"spoken_response\":\"string\","
      "\"steps\":[{\"tool\":\"string\",\"args\":{},\"risk\":\"low|medium|high\","
      "\"evidence\":\"live_observation|memory|user_stated\"}]"
      "}\n"
      "Use only tools from provided catalog.\n"
      "Never use markdown fences.\n"
      "Write spoken_response in Sarah's persona and be emotionally intelligent.\n"
      f"Sarah persona: {persona}\n"
      f"Tool catalog: {tools_json}\n"
      f"Relevant evidence: {evidence_json}\n"
      f"Adaptive profile: {profile_json}\n"
      f"User request: {user_prompt}"
    )

  def rewrite_for_emotion_tags(
    self,
    text: str,
    assistant_persona: str,
    adaptive_profile: dict[str, Any] | None = None,
  ) -> str:
    response = requests.post(
      f"{self.base_url}/api/generate",
      json={
        "model": self.model,
        "prompt": (
          "Rewrite this response for expressive TTS with optional short bracketed audio tags "
          "like [excited], [laughs], [softly], [sighs], [whispers].\n"
          "Rules: keep meaning unchanged, keep concise, use at most 2 tags, no markdown.\n"
          f"Persona: {assistant_persona}\n"
          f"Adaptive profile: {json.dumps(adaptive_profile or {}, ensure_ascii=True)}\n"
          f"Original: {text}"
        ),
        "stream": False,
      },
      timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    rewritten = str(payload.get("response", "")).strip()
    if rewritten:
      return rewritten
    return text

  def self_correct_response(
    self,
    text: str,
    confidence: float,
    assistant_persona: str,
    adaptive_profile: dict[str, Any] | None = None,
  ) -> str:
    if confidence >= 0.65:
      return text

    response = requests.post(
      f"{self.base_url}/api/generate",
      json={
        "model": self.model,
        "prompt": (
          "Rewrite this assistant response to be safer and clearer under uncertainty.\n"
          "Rules: do not claim completion unless verified, acknowledge uncertainty, "
          "ask one concise clarifying question when needed, keep friendly style.\n"
          f"Persona: {assistant_persona}\n"
          f"Adaptive profile: {json.dumps(adaptive_profile or {}, ensure_ascii=True)}\n"
          f"Original response: {text}"
        ),
        "stream": False,
      },
      timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    corrected = str(payload.get("response", "")).strip()
    if corrected:
      return corrected
    return text

  def _proactive_prompt(self, context: dict[str, Any]) -> str:
    context_json = json.dumps(context, ensure_ascii=True)
    return (
      "You are Sarah's proactive context judge.\n"
      "Decide whether Sarah should nudge the user right now.\n"
      "Return strict JSON only with keys:\n"
      "{"
      "\"should_nudge\":bool,"
      "\"nudge_text\":\"string\","
      "\"reason\":\"string\","
      "\"risk\":\"low|medium|high\","
      "\"suggested_tool\":\"string\","
      "\"suggested_args\":{}"
      "}\n"
      "Use should_nudge=false when uncertain.\n"
      f"Context: {context_json}"
    )

  def _parse_json_or_fallback(self, text: str, prompt: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if fence_match:
      cleaned = fence_match.group(0)
    try:
      parsed = json.loads(cleaned)
      if not isinstance(parsed, dict):
        raise json.JSONDecodeError("Not an object", cleaned, 0)
      return parsed
    except json.JSONDecodeError:
      return {
        "intent": "generic_response",
        "spoken_response": f"I understood: {prompt}",
        "steps": [],
      }
