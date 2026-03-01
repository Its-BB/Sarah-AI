# Sarah Desktop AI

<p align="center">
  <strong>A powerful, personality-driven desktop AI assistant with voice, memory, automation, and local-first intelligence.</strong>
</p>

<p align="center">
  Built for real usage: conversation, action-taking, adaptive behavior, and reliable execution.
</p>

---

## Why Sarah

Sarah is designed to feel like a real assistant, not just a command parser:

- **conversational** for normal human chat
- **action-capable** for desktop and browser tasks
- **adaptive** through memory + feedback loops
- **safe and transparent** through confirmations, verification, and logs
- **local-first** with Ollama and optional cloud STT/TTS

If you want a Jarvis-like terminal assistant that can grow into a full UI product, this is the base.

---

## Table of Contents

- [Core Highlights](#core-highlights)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Configuration Guide](#configuration-guide)
- [Run and Runtime Commands](#run-and-runtime-commands)
- [Provider Matrix](#provider-matrix)
- [Safety and Reliability](#safety-and-reliability)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Core Highlights

### Conversation + Action in one runtime
- conversational path for greetings, natural chat, and friend-style interaction
- tool-planning path for actionable tasks and multi-step execution

### Voice-first and text-capable
- voice mode (mic)
- text mode (keyboard)
- hybrid mode (`/listen` for one voice capture while staying text-first)

### Multi-provider STT
- local STT: Faster-Whisper
- cloud STT: Deepgram, Google, ElevenLabs
- primary/fallback routing configurable via env

### Expressive TTS
- ElevenLabs for rich voice
- local TTS fallback when cloud TTS is unavailable
- optional emotion-tag rewriting for expressive delivery

### Adaptive memory
- user preferences and behavioral feedback persisted in memory
- context retrieval for more personalized responses

### Real reliability features
- retry + backoff per tool step
- post-action verification and recovery hints
- browser debug artifact capture (screenshots + HTML dumps)

---

## Architecture

```mermaid
flowchart TD
  input[Input Capture] --> stt[STT Router]
  stt --> intent[Intent and Context Build]
  intent --> conv[Conversation Reply Path]
  intent --> plan[Tool Planning Path]
  plan --> policy[Safety Policy]
  policy --> exec[Action Runner]
  exec --> verify[Verification and Recovery]
  conv --> reply[Response Text]
  verify --> reply
  reply --> tts[TTS Router]
  tts --> output[Voice Output]
  reply --> memory[Memory Store]
  memory --> intent
```

Design principle: **conversation is first-class**, and action execution is gated, verified, and logged.

---

## Project Structure

```text
src/sarah/
  app.py                # runtime loop and orchestration
  cli.py                # command line entrypoint
  config/               # settings and profile loading
  audio/                # capture and VAD
  stt/                  # local/cloud speech-to-text routing
  tts/                  # text-to-speech providers and voice logic
  llm/                  # ollama planning, conversation, self-correction
  planner/              # plan shaping and validation
  executor/             # retries, verification, execution
  tools/                # tool registry and adapters
  automation/           # browser + desktop automation
  memory/               # persistence and retrieval
  context/              # context building and proactive signals
  telemetry/            # structured event logs
```

---

## Setup

### Prerequisites
- Python 3.11+
- Ollama installed and available on your machine
- Windows environment (current automation setup is Windows-first)

### 1) Environment and dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .[dev,audio,voice,automation]
python -m playwright install chromium
```

### 2) Configure local environment

```powershell
Copy-Item .env.example .env -Force
```

Then update `.env` with your preferred providers and keys.

### 3) Start Ollama and pull model

```powershell
ollama serve
ollama pull qwen2.5:3b
```

---

## Configuration Guide

### Recommended default stack
- model: `qwen2.5:3b`
- STT primary: `cloud` (`deepgram`)
- STT fallback: `local`
- TTS provider: `elevenlabs` (auto local fallback if unavailable)

### Key env variables

#### LLM
- `OLLAMA_BASE_URL`
- `OLLAMA_MODEL`

#### STT mode
- `SARAH_STT_PRIMARY=local|cloud`
- `SARAH_STT_FALLBACK=local|cloud`
- `CLOUD_STT_PROVIDER=none|deepgram|google|elevenlabs`

#### STT provider credentials
- `CLOUD_STT_API_KEY` (Deepgram)
- `CLOUD_STT_GOOGLE_CREDENTIALS_JSON` (Google)
- `CLOUD_STT_ELEVENLABS_API_KEY` (ElevenLabs STT)

#### Audio behavior
- `SARAH_MIC_DEVICE` (partial device name match)
- `SARAH_LISTEN_TIMEOUT_SECONDS`
- `SARAH_TEXT_MODE=true|false`

#### TTS
- `SARAH_TTS_PROVIDER=local|elevenlabs`
- `ELEVENLABS_API_KEY`
- `ELEVENLABS_VOICE_ID`
- `ELEVENLABS_MODEL_ID` (recommended: `eleven_v3`)

---

## Run and Runtime Commands

### Check effective runtime config

```powershell
python -m sarah.cli status
```

### Start assistant

```powershell
python -m sarah.cli run
```

### Runtime commands inside Sarah
- `mode text`
- `mode voice`
- `mode hybrid`
- `/listen` (in hybrid mode)
- `/say <text>`
- `exit`

### Adaptive tone feedback examples
- `be calmer`
- `be more playful`
- `be less energetic`
- `that tone was too much`

---

## Provider Matrix

| Capability | Local | Deepgram | Google | ElevenLabs |
|---|---:|---:|---:|---:|
| STT | Faster-Whisper | Yes | Yes | Yes |
| TTS | pyttsx3 | No | No | Yes |
| Emotion-rich speech | Limited | No | No | Yes (model-dependent) |

---

## Safety and Reliability

- high-risk actions require explicit confirmation
- retries + exponential backoff for tool steps
- post-action verification and recovery hints
- browser failure diagnostics saved to `data/logs/browser/`
- structured event traces in `data/logs/events.jsonl`
- local memory persistence with retrieval-based adaptation

---

## Troubleshooting

### "Stuck on Listening..."
- verify mic permissions in Windows
- set `SARAH_MIC_DEVICE` to part of your device name
- increase `SARAH_LISTEN_TIMEOUT_SECONDS` if needed

### Hearing robotic voice instead of ElevenLabs
- check terminal output for ElevenLabs errors
- common cause: billing/auth issues on ElevenLabs account
- Sarah falls back to local TTS automatically when cloud TTS fails

### Cloud STT not being used
- run `python -m sarah.cli status`
- confirm:
  - `stt_primary=cloud`
  - `stt_cloud_provider` matches your intended provider

---

## Roadmap

- richer cross-app desktop automation
- startup diagnostics and provider health checks
- session memory summarization
- plugin/tool extension framework
- GUI layer on top of terminal runtime

---

## Contributing

Contributions are welcome. Open an issue with:
- what you want to add/fix
- expected behavior
- logs/repro steps (if a bug)

For larger changes, discuss design direction first so architecture stays consistent.

---

## License

This project is licensed under the MIT License. See `LICENSE`.
