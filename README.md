# AI Desk Mate

A local AI companion featuring a 2D VTuber-style animated avatar, connected to a modular AI brain backend. Designed to reside on your desktop as an always-on-top overlay, the companion interacts via text or voice, offering customizable personality, voice, and visual representation. It can run **fully offline** — local LLM (llama.cpp), local TTS (Piper), and local voice input (Whisper) — see [Local / Offline Mode](#local--offline-mode).

## Architecture Overview

The system follows a client-server design pattern:

| Component | Technology | Role |
|-----------|-----------|------|
| **Backend** | Python + FastAPI | AI brain: LLM integration, TTS synthesis, dialogue management |
| **Frontend** | Tauri 2.0 + Vue.js | Desktop app: avatar rendering, audio playback, user interface |
| **Avatar** | PixiJS + pixi-live2d-display | 2D Live2D model rendering with lip sync |
| **Communication** | WebSocket | Real-time streaming of text and audio between frontend and backend |

The backend implements a **Provider Abstraction Layer** that makes it straightforward to swap between cloud APIs (OpenAI, ElevenLabs) and local alternatives (llama.cpp, Piper TTS) without changing any application logic.

## Prerequisites

### Backend

- **Python 3.11+** — required for the FastAPI backend
- **pip** — Python package manager

### Frontend

- **Node.js 18+** — for the web frontend build tooling
- **pnpm** — fast Node.js package manager (`npm install -g pnpm`)
- **Rust toolchain** — required for Tauri compilation ([install via rustup](https://rustup.rs/))
- **Tauri system dependencies** — see [Tauri Prerequisites](https://v2.tauri.app/start/prerequisites/)

### API Keys (for cloud providers)

| Provider | Required? | Purpose |
|----------|-----------|---------|
| OpenAI | Yes (for cloud LLM) | GPT-4o-mini / GPT-4o text generation |
| ElevenLabs | No (optional) | High-quality TTS voices |
| Edge TTS | N/A (free, no key) | Default TTS provider, works out of the box |

## Quick Start

> **Windows shortcut:** after the one-time setup below (Python venv, `npm install`,
> and the Live2D assets), start everything with the included launchers —
> `start_desk_mate.bat` (web mode) or double-click `start_desk_mate_desktop.bat`
> (Tauri desktop overlay). Each opens a backend and a frontend window and tees
> output to `deskmate_backend.log` / `deskmate_frontend.log`. **Keep both windows
> open** while using the app.
>
> See [`CHANGELOG.md`](CHANGELOG.md) for setup notes and
> [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the design.

### 1. Clone and Configure

```bash
cd ai-desk-mate

# Copy environment template and add your API keys
cp .env.example backend/.env
# Edit backend/.env with your actual API keys
```

### 2. Start the Backend

```bash
cd backend

# Create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the server
python run.py
```

The backend will start at `http://localhost:8000`. You can verify it's running by visiting `http://localhost:8000/docs` for the interactive API documentation.

### 3. Start the Frontend

```bash
cd frontend

# Install dependencies (npm; pnpm also works)
npm install

# Run in development mode (web only, no Tauri)
npm run dev

# OR run with Tauri (desktop app with transparent window)
npm run tauri -- dev
```

The web frontend will be available at `http://localhost:1420`. When running with Tauri, a native desktop window will appear.

### 4. Add the Live2D assets (required, not bundled)

The Live2D **Cubism Core** runtime and the **model** are proprietary/licensed and
are not included in this repo. Download both once:

1. **Cubism Core** — save [`live2dcubismcore.min.js`](https://cubism.live2d.com/sdk-web/cubismcore/live2dcubismcore.min.js)
   to `frontend/public/live2dcubismcore.min.js`.
2. **Model (Hiyori free sample)** — download from
   [Live2D Sample Models](https://www.live2d.com/en/learn/sample/) and extract into
   `frontend/public/live2d/hiyori/` so that
   `frontend/public/live2d/hiyori/hiyori_free_t08.model3.json` exists.

Full instructions and the exact texture layout are in
[`frontend/public/live2d/README.md`](frontend/public/live2d/README.md).

## Project Structure

```
ai-desk-mate/
├── backend/                    # Python FastAPI application
│   ├── app/
│   │   ├── api/                # REST and WebSocket endpoints
│   │   │   ├── routes.py       # REST API (config, status, personas)
│   │   │   └── websocket.py    # WebSocket handler (streaming chat)
│   │   ├── core/               # Configuration system
│   │   │   └── config.py       # YAML config + env settings loader
│   │   ├── models/             # Pydantic schemas
│   │   │   └── schemas.py      # Request/response models
│   │   ├── providers/          # Swappable provider implementations
│   │   │   ├── base.py         # Abstract base classes (LLMProvider, TTSProvider)
│   │   │   ├── llm/
│   │   │   │   └── openai_provider.py   # OpenAI-compatible LLM
│   │   │   └── tts/
│   │   │       ├── elevenlabs_provider.py  # ElevenLabs streaming TTS
│   │   │       └── edge_tts_provider.py    # Free Edge TTS fallback
│   │   ├── services/           # Business logic
│   │   │   ├── dialogue_manager.py  # Conversation history & state
│   │   │   └── orchestrator.py      # Central coordination service
│   │   └── main.py             # FastAPI app entry point
│   ├── data/
│   │   ├── config.yaml         # Runtime configuration
│   │   └── personas/           # Persona prompt files
│   │       ├── default.yaml
│   │       ├── anime_assistant.yaml
│   │       └── coding_buddy.yaml
│   ├── requirements.txt
│   ├── run.py                  # Convenience run script
│   └── .env.example
├── frontend/                   # Tauri + Vue.js application
│   ├── src/
│   │   ├── components/         # Vue UI components
│   │   │   ├── AvatarView.vue      # Live2D canvas container
│   │   │   ├── ChatPanel.vue       # Chat messages + input
│   │   │   ├── SettingsPanel.vue   # Configuration UI
│   │   │   └── StatusIndicator.vue # Connection status
│   │   ├── core/               # Core modules
│   │   │   ├── websocket.ts    # WebSocket client with reconnection
│   │   │   └── audio.ts        # Audio playback + RMS lip sync
│   │   ├── render/             # Rendering
│   │   │   └── live2d.ts       # PixiJS + Live2D integration
│   │   ├── styles/
│   │   │   └── main.css        # Global styles
│   │   ├── App.vue             # Root component
│   │   └── main.ts             # Vue app entry point
│   ├── src-tauri/              # Tauri (Rust) configuration
│   │   ├── src/main.rs         # Tauri entry point
│   │   ├── tauri.conf.json     # Window config (transparent, always-on-top)
│   │   └── Cargo.toml
│   ├── public/
│   │   └── live2d/             # Live2D model files go here
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
├── .env.example                # API keys template
├── .gitignore
└── README.md
```

## Configuration

### Runtime Configuration (`backend/data/config.yaml`)

The YAML configuration file controls which providers and settings are active:

```yaml
llm:
  provider: openai          # openai | llamacpp
  model: gpt-4o-mini        # Model name
  base_url: null            # Custom endpoint (for llama.cpp)
  temperature: 0.8
  max_tokens: 1024

tts:
  provider: edge_tts        # edge_tts | elevenlabs
  voice: en-US-AvaNeural    # Voice identifier

persona:
  name: default             # Persona config file name
```

### Persona Files (`backend/data/personas/*.yaml`)

Each persona defines a character with its own system prompt, greeting, and personality:

```yaml
display_name: "AI Companion"
greeting: "Hello! I'm your AI desk mate."
system_prompt: |
  You are a friendly AI companion...
```

Three sample personas are included: **default**, **anime_assistant** (Sakura-chan), and **coding_buddy**.

### Settings Panel

The frontend includes a settings panel (gear icon) where you can switch providers, models, voices, and personas at runtime without restarting.

## API Reference

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| GET | `/api/status` | System status (active providers, connections) |
| GET | `/api/config` | Current configuration |
| POST | `/api/config` | Update configuration |
| GET | `/api/personas` | List available personas |
| GET | `/api/providers` | List available providers |
| GET | `/api/llm/health` | Whether the LLM endpoint is reachable (optional `?base_url=`) |
| GET | `/api/tts/voices` | Available TTS voices (optional `?provider=`) |
| POST | `/api/transcribe` | Transcribe raw audio body → `{ "text": ... }` (voice input) |
| GET | `/api/chat/history` | Conversation history |
| POST | `/api/chat/clear` | Clear conversation history |

### WebSocket Protocol (`ws://localhost:8000/ws`)

Messages are JSON objects with `type` and `data` fields:

**Client to Server:**

| Type | Data | Description |
|------|------|-------------|
| `chat` | string | User message text |
| `config_update` | object | Configuration changes |
| `interrupt` | null | Stop current generation |

**Server to Client:**

| Type | Data | Description |
|------|------|-------------|
| `text_chunk` | string | Streaming text fragment |
| `text_done` | string | Complete response text |
| `audio_chunk` | string (base64) | Audio data chunk |
| `audio_done` | null | Audio stream complete |
| `emotion` | string | Detected emotion for avatar |
| `error` | string | Error message |
| `status` | object | Status/greeting message |

## Adding New Providers

The provider pattern is designed for easy extension. To add a new provider:

### New LLM Provider

1. Create a new file in `backend/app/providers/llm/`
2. Inherit from `LLMProvider` (in `providers/base.py`)
3. Implement `generate_response()`, `is_available()`, `name`, and `display_name`
4. Register it in the orchestrator's `_init_llm_provider()` method

### New TTS Provider

1. Create a new file in `backend/app/providers/tts/`
2. Inherit from `TTSProvider` (in `providers/base.py`)
3. Implement `synthesize_speech()`, `is_available()`, `get_available_voices()`, `name`, and `display_name`
4. Register it in the orchestrator's `_init_tts_provider()` method

### Using llama.cpp as a Local LLM

Since the OpenAI provider supports any OpenAI-compatible endpoint, you can use llama.cpp server directly:

```bash
# Start llama.cpp server
./llama-server -m your-model.gguf --port 8080

# In backend/.env or config:
OPENAI_API_BASE=http://localhost:8080/v1
OPENAI_API_KEY=not-needed
```

Then select "llama.cpp (Local)" in the settings panel and set the base URL.

## Desktop Window Controls

The Tauri overlay is transparent, borderless, and always-on-top, so it has no
title bar. Version 1.1 adds these controls:

- **Drag to move** — click and drag anywhere on the avatar or transparent
  background to reposition the window. The chat and settings panels are excluded,
  so interacting with them never moves the overlay.
- **System tray** — a tray icon provides **Show/Hide**, **Settings**, and
  **Quit**. Left-clicking the tray icon toggles the window's visibility.
- **Clean exit** — **Ctrl+Q** (Cmd+Q on macOS), the tray **Quit** item, or a
  `POST /api/shutdown` all trigger a graceful shutdown: audio and WebSocket are
  closed, the backend stops, and port 8000 is freed.

## Local / Offline Mode

As of **v1.2**, every part of the pipeline can run locally with no cloud APIs.
The GPU is reserved for the LLM; TTS and voice input run on CPU.

### Local LLM — llama.cpp

Start any OpenAI-compatible local server, e.g. `llama-server` from llama.cpp:

```bash
llama-server -m your-model.gguf --port 8080
```

In the Settings panel, choose **llama.cpp (Local)**, set the base URL
(`http://localhost:8080/v1` by default), and click **Test connection**. The
provider streams from the local model exactly like the cloud path.

### Local TTS — Piper

Choose **Piper (Local)** as the TTS provider. Runs on CPU (~sub-second per
sentence), no API key. Download a voice model once — see
[`backend/data/piper_voices/README.md`](backend/data/piper_voices/README.md):

```bash
cd backend
python -m piper.download_voices en_US-lessac-medium --download-dir data/piper_voices
```

### Voice input — Whisper

Click the 🎤 button next to Send, speak, then click ⏹ to stop. The recording is
transcribed on CPU by [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
and sent as a chat message. The model (default `base`) auto-downloads on first
use — see [`backend/data/whisper_models/README.md`](backend/data/whisper_models/README.md).
Model size is configurable in `backend/data/config.yaml` under `stt`.

## Lip Sync

Version 1.1 ships **working RMS-based lip sync**: as TTS audio plays, the Web
Audio API computes a true time-domain RMS volume level (0.0–1.0) that drives the
Live2D model's `ParamMouthOpenY` parameter, producing mouth movement
synchronized with speech. An adaptive normalization pass keeps quiet voices
visible.

## Development Notes

- The backend runs on port **8000** by default
- The frontend dev server runs on port **1420**
- WebSocket connection is at `ws://localhost:8000/ws`
- The Tauri window is configured as transparent, borderless, and always-on-top
- Hot reload is enabled for both backend (uvicorn --reload) and frontend (Vite HMR)

## Roadmap

- **Phase 1 (MVP):** ✅ Delivered — avatar rendering, streaming chat, TTS, provider abstraction.
- **Phase 2 (v1.1):** ✅ Delivered — drag-to-move window, system tray + clean exit, working lip sync. Still planned: click-through windows, emotional expressions.
- **Phase 3 (v1.2):** ✅ Delivered — local LLM (llama.cpp), local TTS (Piper), voice input (Whisper). See [Local / Offline Mode](#local--offline-mode).
- **Phase 4:** Mobile support (iOS/Android), Raspberry Pi deployment.

## License

This project is for personal/educational use. Live2D models are subject to their own licensing terms. Please review the [Live2D Free Material License](https://www.live2d.com/en/terms/live2d-free-material-license-agreement/) before distributing.
