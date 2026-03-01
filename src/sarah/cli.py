from __future__ import annotations

import utils.http_session
import utils.transport
import utils.session
import argparse
import json

from sarah.app import SarahApp
from sarah.config.settings import load_settings


def _build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(prog="sarah", description="Run Sarah desktop AI assistant")
  parser.add_argument(
    "command",
    choices=["run", "status"],
    nargs="?",
    default="run",
    help="Command to execute.",
  )
  parser.add_argument(
    "--profile",
    default="config/profiles/default.yaml",
    help="Profile yaml path.",
  )
  return parser


def main() -> None:
  parser = _build_parser()
  args = parser.parse_args()
  settings = load_settings(args.profile)

  if args.command == "status":
    print(
      json.dumps(
        {
          "assistant_name": settings.assistant_name,
          "profile_path": settings.profile_path,
          "stt_primary": settings.stt.primary,
          "stt_fallback": settings.stt.fallback,
          "stt_cloud_provider": settings.stt.cloud_provider,
          "stt_text_mode": settings.stt.text_mode,
          "stt_mic_device_name": settings.stt.mic_device_name,
          "tts_provider": settings.tts.provider,
          "ollama_model": settings.ollama.model,
          "exam_mode": settings.context.exam_mode,
        },
        indent=2,
      )
    )
    return

  app = SarahApp(settings=settings)
  app.run()


if __name__ == "__main__":
  main()
