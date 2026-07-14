# AI Desk Mate — Changelog

## [1.3.1] — 2026-07-13 — UX Refinements: Trading Card Layout & Emotion Tags

Branch: `v1.3.1-ux-refinements`. All paths relative to `ai-desk-mate/`.

### Refinement 1 — Trading Card Layout

The chat panel previously floated over the avatar (absolute-positioned, up to
60vh tall), so accumulating messages progressively obscured the character. The
window is now laid out like a trading card: the avatar owns the top 2/3 and
the chat lives in a fixed bottom-1/3 frame that can never grow into or overlap
the avatar area.

**Files changed:**

| File | Change |
|------|--------|
| `frontend/src/App.vue` | Template restructured into a vertical flex column: `.avatar-zone` (`flex: 2`, hosts `AvatarView` plus the floating status/settings chrome) above `.chat-zone` (`flex: 1`, hosts `ChatPanel`). Both zones use `min-height: 0` + `overflow: hidden`, making the 2/3 : 1/3 split a hard boundary. |
| `frontend/src/styles/main.css` | `.chat-panel` is no longer absolute-positioned — it fills `.chat-zone` (`width/height: 100%`) with a `2px` accent `border-top` for clean visual separation from the avatar. `.chat-messages` becomes the only scrollable region (`flex: 1; min-height: 0; overflow-y: auto`, the old `max-height: 300px` cap removed); `.chat-input-container` is a fixed row (`flex: 0 0 auto`) at the bottom of the frame. `.settings-panel` max-height now caps relative to the avatar zone. |
| `frontend/src/components/AvatarView.vue` | Added a `ResizeObserver` on the avatar container — the canvas now lives in a zone whose size is not the window size, so window-`resize` events alone were no longer sufficient to keep the renderer sized correctly. |

**Behaviour:** messages scroll independently inside the bottom frame; the
input row stays pinned; the avatar is never covered regardless of how long the
conversation gets.

### Refinement 2 — Emotion Tags Instead of Emoji

The model previously salted responses with emoji, which TTS read aloud
("smiley face emoji"). Responses now use inline emotion tags (`[excited]`,
`[giggles]`, `[sad]`, `[whispers]`, …) which are handled differently per
consumer: rendered expressively by ElevenLabs, stripped for Edge TTS/Piper,
parsed to drive the avatar, and displayed as subtle chips in chat.

**New module — `backend/app/core/emotion_tags.py`** (single source of truth):

| Symbol | Purpose |
|--------|---------|
| `BASE_SYSTEM_INSTRUCTION` | Output rules prepended to every persona: never use emoji; express emotion via inline square-bracket tags, at most 1–2 per response. |
| `build_system_prompt(persona_prompt)` | Composes base instruction + persona prompt. |
| `EMOTION_TAG_RE` | `\[([a-z]+(?:[ -][a-z]+){0,2})\]` — deliberately narrow (1–3 lowercase words) so `[1]`, `[TODO]` etc. are not mistaken for emotion tags. |
| `strip_emotion_tags(text)` | Removes tags and tidies leftover whitespace/punctuation spacing. |
| `detect_emotion_from_tags(text)` | Maps the first recognized tag to an avatar emotion bucket (`happy`/`sad`/`surprised`/`thinking`/`angry`) via a ~30-entry vocabulary; multi-word tags fall back to their first word (`[laughs nervously]` → happy). |

**Backend integration:**

| File | Change |
|------|--------|
| `backend/app/services/orchestrator.py` | System prompt is now `build_system_prompt(persona.system_prompt)` at init **and** on persona switch — the base instruction applies to all personas without editing persona files. Emotion detection tries tags first, keeping the old keyword regex as a fallback for untagged responses (emoji removed from the `happy` pattern). TTS text is passed through unchanged when the provider `supports_emotion_tags`, otherwise tags are stripped before synthesis. |
| `backend/app/providers/base.py` | New `TTSProvider.supports_emotion_tags` property, default `False`. |
| `backend/app/providers/tts/elevenlabs_provider.py` | Overrides `supports_emotion_tags` → `True` (ElevenLabs natively renders `[excited]`, `[whispers]`, `[giggles]` as expressive speech). Edge TTS and Piper inherit the default and get tag-stripped text. |

**Frontend integration:**

| File | Change |
|------|--------|
| `frontend/src/components/ChatPanel.vue` | Assistant messages are segmented with a mirror of the backend tag regex and rendered as text + `.emotion-chip` spans — tags appear as subtle pill indicators instead of raw `[bracket]` text. Plain-text rendering throughout (no `v-html`), so there is no injection surface. |
| `frontend/src/styles/main.css` | `.emotion-chip` styling: small translucent pill in the accent palette, italic, non-selectable. |
| `frontend/src/render/live2d.ts` | `setExpression()` now checks whether the model actually has `.exp3.json` expressions. If yes, sets the expression by name; if not (the free Hiyori sample ships motions only), falls back to playing a motion — preferring a group named after the emotion, then `TapBody`/`Tap`/`Idle` — so emotions remain visibly acknowledged. |

**Data flow:** LLM emits tagged text → orchestrator detects the first tag →
`emotion` WebSocket event drives the avatar; full tagged text goes to chat
(chips) and to history (so the model sees its own tag usage); TTS receives
tagged or stripped text depending on the provider.

**Limitations:** tag emission depends on the model following the instruction
— small local models may still occasionally emit emoji or skip tags (the
keyword fallback covers untagged responses, but emoji that slip through will
still be read by TTS). ElevenLabs' tag rendering is model-dependent (v2/v3
expressive models honour more tags than older ones); unrenderable tags are
ignored rather than read aloud.

### Post-test fixes

Cleanup found while testing the layout above:

| File | Fix |
|------|-----|
| `frontend/src/render/live2d.ts` | Avatar framing + scaling. `fitModel()` was rewritten to be both correct and idempotent: (1) scale is reset to 1 before measuring the model's size — `model.width/height` reflect the *current* scale in pixi-live2d-display, so reading them across repeated calls (init + window resize + `ResizeObserver`, which fires on `observe()`) compounded the scale and blew the model up until only the top of the head showed; resetting first makes the same width/height always yield the same fit. (2) Framing is a portrait/bust shot: centre anchor `(0.5, 0.5)` (Live2D content is centred in the canvas with head/foot padding), `Math.min(w/mW, h/mH) * 1.4` zoom (legs intentionally cropped), positioned at `y = height * 0.6` so the head sits with headroom for idle breathing/fidget motion (at `0.45` the eyes clipped the top of the frame). |
| `frontend/src/components/AvatarView.vue`, `frontend/src/styles/main.css` | `.avatar-container` was `position: absolute`, which took it out of the flex flow so `.avatar-zone` reported zero height to `getBoundingClientRect()` / the `ResizeObserver`. Changed to `position: relative` + `width/height: 100%` (canvas set to `display: block`, 100%×100%) so it fills the zone. |
| `backend/data/personas/anime_assistant.yaml` | Removed a trailing sparkles emoji from Sakura-chan's greeting (TTS read it aloud as "sparkles emoji"). The other two personas were already emoji-free. |

---

## [1.2.0] — 2026-07-12 — Phase 3: Local-First Inference

Branch: `v1.2.0-phase-3`. All paths relative to `ai-desk-mate/`. Adds a fully
local, offline-capable stack: LLM via llama.cpp, TTS via Piper, and voice input
via Whisper. GPU is reserved for the LLM; TTS and STT run on CPU.

### Feature A — Local LLM via llama.cpp

The `llamacpp` provider option existed in config and the settings UI but was
never wired up — `Orchestrator._init_llm_provider()` always built an
`OpenAILLMProvider` regardless of the selected provider. Local LLM now works as a
first-class provider, pointed at any OpenAI-compatible local server
(`llama-server --port 8080`).

**Files changed:**

| File | Change |
|------|--------|
| `backend/app/core/config.py` | Added `LLMConfig.local_base_url` (default `http://localhost:8080/v1`) — used when the provider is `llamacpp` and no explicit `base_url` is set. |
| `backend/app/providers/llm/llamacpp_provider.py` | **New.** `LlamaCppLLMProvider` subclasses `OpenAILLMProvider` (the local server speaks the OpenAI Chat Completions API) and overrides `name`/`display_name` so status and health surfaces read "llama.cpp (Local)" instead of "OpenAI". |
| `backend/app/providers/llm/openai_provider.py` | Constructor falls back to a placeholder `api_key` (`sk-no-key-required`) — the OpenAI SDK rejects an empty key, but keyless local servers ignore it. |
| `backend/app/services/orchestrator.py` | `_init_llm_provider()` now branches on `provider`: `llamacpp` builds `LlamaCppLLMProvider` at `base_url or local_base_url`; everything else uses `OpenAILLMProvider` at `base_url or openai_api_base`. |
| `backend/app/api/routes.py` | **New** `GET /api/llm/health` — reports whether the active LLM endpoint is reachable. Accepts an optional `base_url` query param to probe a specific endpoint (so the settings panel can test a URL before it is applied). |
| `frontend/src/components/SettingsPanel.vue` | llama.cpp section gains a **Test connection** button + reachable / not-reachable indicator that calls `/api/llm/health`. |

**Verified end-to-end:** with `llama-server` running an 18.4B GGUF on :8080,
the health probe reports reachable, switching the provider streams chat tokens
from the local model over the WebSocket, and status shows "llama.cpp (Local)".

### Feature B — Local TTS via Piper

A third TTS provider alongside Edge TTS and ElevenLabs: local neural speech via
[Piper](https://github.com/OTTOMATIC-IO/piper) (`piper-tts`), running on **CPU**
(the GPU is reserved for a local llama.cpp model). No API key or network needed
once a voice model is present.

**Files changed:**

| File | Change |
|------|--------|
| `backend/app/providers/tts/piper_provider.py` | **New.** `PiperTTSProvider` implementing `TTSProvider`. Lazy-loads + caches the `PiperVoice` (reloads on voice change), synthesizes the full utterance to a single in-memory WAV via `synthesize_wav`, and runs the CPU-bound call in a thread (`asyncio.to_thread`) so it never blocks the event loop. |
| `backend/app/core/config.py` | Added `PIPER_VOICES_DIR` (`data/piper_voices/`) and `TTSConfig.piper_voice` (default `en_US-lessac-medium`). |
| `backend/app/services/orchestrator.py` | `_init_tts_provider()` gains a `piper` branch; `update_config()` routes `tts_voice` to `piper_voice` when the provider is Piper; new `get_voices_for_provider()` lists a provider's voices without switching to it. |
| `backend/app/api/routes.py` | `/api/tts/voices` accepts an optional `?provider=` param; `/api/providers` lists Piper; `/api/config` returns the Piper voice when Piper is active. |
| `frontend/src/core/audio.ts` | Playback blob type is now chosen from the audio's magic bytes — `audio/wav` for Piper's RIFF output, `audio/mpeg` otherwise. Previously hardcoded to `audio/mpeg`, which would not play WAV. |
| `frontend/src/components/SettingsPanel.vue` | Added the "Piper (Local)" option; voices are refetched (per selected provider) when the provider changes, defaulting the voice so Apply never sends a foreign voice id. |
| `backend/requirements.txt` | Added `piper-tts>=1.4.2`. |
| `backend/data/piper_voices/README.md` | **New.** Download instructions; models are gitignored (large, not redistributed). |

**Voice models** (`<name>.onnx` + `.onnx.json`) are excluded from the repo and
downloaded with `python -m piper.download_voices <name> --download-dir data/piper_voices`.

**Verified end-to-end:** Piper synthesizes a valid WAV (~0.7s/sentence on CPU),
and a full `process_message` run with Piper selected emits `audio_chunk` WAV
bytes that survive the WebSocket base64 round-trip.

### Feature C — Voice input via Whisper

Speak to the desk mate: a mic button records audio, the backend transcribes it
with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) on **CPU**, and
the transcript is sent through the existing chat pipeline. STT is kept decoupled
via a plain REST endpoint — no new WebSocket message types.

**Files changed:**

| File | Change |
|------|--------|
| `backend/app/services/stt.py` | **New.** `WhisperTranscriber` — lazy-loads + caches the faster-whisper model on first use (so startup stays fast), runs the CPU-bound transcribe in a thread (`asyncio.to_thread`), and decodes any ffmpeg-readable audio (WebM/Opus from the browser). |
| `backend/app/core/config.py` | Added `WHISPER_MODELS_DIR` (`data/whisper_models/`) and `STTConfig` (model `base`, language `en`, `cpu`, `int8`), wired into `AppConfig.stt`. |
| `backend/app/services/orchestrator.py` | Constructs the transcriber during init (cheap; model is lazy-loaded) and exposes `transcribe()`. |
| `backend/app/api/routes.py` | **New** `POST /api/transcribe` — takes the raw audio body, returns `{"text": ...}`. |
| `frontend/src/core/mic.ts` | **New.** `MicRecorder` — `getUserMedia` + `MediaRecorder` capture, returns the recorded blob. |
| `frontend/src/components/ChatPanel.vue` | Mic button next to Send: click to record (turns red), click to stop → POST to `/api/transcribe` → auto-send the transcript. Surfaces a message if mic permission is denied. |
| `backend/requirements.txt` | Added `faster-whisper>=1.2.1`. |
| `backend/data/whisper_models/README.md` | **New.** Notes on auto-download / model sizes; models are gitignored. |

**Models** auto-download into `data/whisper_models/` on first use (gitignored).
Default is `base` (configurable in `config.yaml`).

**Verified end-to-end:** a Piper-synthesized phrase transcribed back **exactly**
by Whisper `base` on CPU (~1s), both directly through `orchestrator.transcribe()`
and over the live `POST /api/transcribe` HTTP endpoint. (Interactive mic capture
/ permission prompt is confirmed in the running app.)

---

## [1.1.0] — 2026-07-12 — Phase 2: Draggable Window, Clean Exit, Lip Sync

Branch: `phase-2-dev`

Three features added to the Tauri desktop overlay. All paths relative to
`ai-desk-mate/`.

---

### Feature 1 — Draggable Window

The overlay window is transparent, borderless, and always-on-top, so there is
no title bar to grab. Clicking and dragging anywhere on the avatar or the
transparent background now repositions the window via Tauri 2's
`window.startDragging()` API.

**Files changed:**

| File | Change |
|------|--------|
| `frontend/src-tauri/capabilities/default.json` | **New.** Tauri 2 capability file granting `core:default`, `core:window:allow-start-dragging`, `core:window:allow-close`, `core:window:allow-hide`, `core:window:allow-show`, `core:window:allow-set-focus`, and `shell:allow-open` to the `main` window. Without this file, `startDragging()` is blocked by the ACL and silently fails. |
| `frontend/src-tauri/tauri.conf.json` | Added explicit `"label": "main"` to the window entry so the capability `"windows": ["main"]` matches. |
| `frontend/src/core/windowDrag.ts` | **New.** `installWindowDrag()` attaches a `mousedown` listener on `document`. On primary-button single-click it calls `appWindow.startDragging()`, handing the drag off to the OS window manager. Interactive elements (`input`, `textarea`, `button`, `a`, `[contenteditable]`, `[data-no-drag]`) and their descendants are excluded via `closest()` so clicking the chat panel or settings never moves the window. No-op in web mode. |
| `frontend/src/App.vue` | Calls `installWindowDrag()` on mount and cleans up on unmount. |
| `frontend/src/components/ChatPanel.vue` | Root `<div>` gets `data-no-drag` so the entire chat panel is excluded from drag. |
| `frontend/src/components/SettingsPanel.vue` | Same as ChatPanel. |

**How it works:** `startDragging()` is a Tauri IPC call that tells the OS to
enter native window-move mode. The browser sees only the initial `mousedown`;
no `mousemove`/`mouseup` tracking is needed on the JS side.

---

### Feature 2 — Clean Exit

Previously the only way to quit was to kill the PowerShell windows or the
process. Three exit paths are now available.

#### System tray icon

`frontend/src-tauri/src/main.rs` is substantially rewritten. The `setup`
closure builds a tray icon (using the app's default icon) with a three-item
menu:

| Item | Behaviour |
|------|-----------|
| **Show/Hide** | Toggles the overlay window's visibility. |
| **Settings** | Shows the overlay and emits `open-settings` to the webview, which opens the settings panel. |
| **Quit** | Calls `request_quit()` — emits `quit-requested` to the webview and starts a 3-second Rust fallback timer. The frontend receives the event, runs graceful shutdown (see below), then invokes `quit_app`, which calls `app.exit(0)`. If the webview never responds, the timer fires `app.exit(0)` unconditionally. |

Left-clicking the tray icon also toggles Show/Hide.

#### Keyboard shortcut — Ctrl+Q / Cmd+Q

`frontend/src/core/appExit.ts` (new) installs a `keydown` listener on
`window`. Ctrl+Q (or Cmd+Q on macOS) triggers the same graceful shutdown
sequence and then invokes `quit_app`.

#### Graceful shutdown sequence

1. `audioManager.dispose()` — stops playback and closes the `AudioContext`.
2. `wsClient.disconnect()` — closes the WebSocket without scheduling a
   reconnect.
3. Best-effort POST to `http://localhost:8000/api/shutdown` with a 1.5 s
   timeout — signals the backend to stop.
4. `invoke("quit_app")` — calls the Rust command that calls `app.exit(0)`.

#### Backend `/api/shutdown` endpoint

`backend/app/api/routes.py` gains a `POST /api/shutdown` route. It schedules
an async task that waits 200 ms (to let the HTTP response flush), then sends
`SIGTERM` (Linux/macOS) or `SIGINT` (Windows) to its own PID. Uvicorn treats
either signal as a clean shutdown, runs the FastAPI lifespan teardown, and
exits. Under `--reload`, the reloader supervisor also exits once the worker
stops.

**Limitation:** when the app is launched via `start_desk_mate.bat`, the two
PowerShell *console windows* are started with `-NoExit` and remain open after
the backend and frontend processes exit. Closing them requires either pressing
Ctrl+C in each window or closing the window manually. Fully automating console
teardown would require changing the launcher scripts (out of scope for this
phase).

**Files changed:**

| File | Change |
|------|--------|
| `frontend/src-tauri/src/main.rs` | Rewritten: `quit_app` Tauri command, `toggle_main_window` helper, `request_quit` with 3 s fallback, tray icon with Show/Hide / Settings / Quit menu, left-click toggle. |
| `frontend/src/core/appExit.ts` | **New.** `gracefulShutdown()`, `quitApp()`, `installAppExit()` (Ctrl+Q listener + `quit-requested` event listener). |
| `frontend/src/App.vue` | Calls `installAppExit()` on mount; listens for `open-settings` event to open the settings panel. |
| `backend/app/api/routes.py` | Added `POST /api/shutdown` endpoint. |

---

### Feature 3 — Lip Sync (working)

The scaffolded lip sync was wired up but never visibly moved the avatar's
mouth. Two separate bugs prevented it from working:

**Bug 1 — Frequency-domain averaging instead of time-domain RMS.**
The old `startLipSync()` called `getByteFrequencyData()` and averaged the
magnitude bins. Frequency-magnitude averages are dominated by spectral
distribution, not loudness, and produce near-constant low values regardless of
speech volume. Fixed by switching to `getFloatTimeDomainData()` and computing
true RMS over the time-domain samples (which are −1…1 floats). An adaptive
peak-normalization pass ensures quiet TTS voices still open the mouth fully.

**Bug 2 — Ticker ordering: idle motion overwrote our mouth value every frame.**
`pixi-live2d-display` adds its own Pixi ticker callback when the model is
attached to the stage (`app.stage.addChild(model)`). Idle motions write
`ParamMouthOpenY` inside that callback. The old code added our update ticker
*before* `addChild`, so the motion update ran after us and reset the parameter
to its motion-driven value every frame — making lip sync invisible. Fixed by
adding our ticker callback *after* `addChild`.

**Additional fixes:**

- `AnalyserNode.fftSize` raised from 256 to 2048 for a wider RMS window
  (~46 ms at 44.1 kHz), which smooths out per-frame noise.
- The `animationFrame` guard (`if (this.animationFrame !== null) return`)
  previously blocked re-entry after a stop because the frame id was never
  cleared on the `ended` path. The loop now self-terminates by checking the
  audio element's `paused`/`ended` state each frame, and the id is cleared
  before the callback fires `lipSyncCallback(0)`.
- `AudioContext.resume()` is awaited before each playback attempt. A suspended
  context (browser autoplay policy) produces all-zero analyser output; the old
  code resumed but didn't await, so the first few frames could still read zeros.
- Mouth parameter id is resolved once at model-load time
  (`resolveMouthParam()`) rather than probed on every frame.
- Object URLs for audio blobs are revoked after playback ends to avoid memory
  leaks.

**Files changed:**

| File | Change |
|------|--------|
| `frontend/src/core/audio.ts` | Rewritten: time-domain RMS, adaptive normalization, `play`/`ended`/`pause`/`error` event-driven loop lifecycle, `AudioContext.resume()` awaited, object URL cleanup. |
| `frontend/src/render/live2d.ts` | `resolveMouthParam()` helper resolves parameter id at load; `update()` ticker added after `addChild`; mouth snaps to 0 when target is 0. |

---

## [0.1.0] — 2026-07-12 — Get-it-running session

Brought the project up end-to-end from a fresh checkout: backend (FastAPI),
frontend web mode, and the Tauri desktop overlay — plus fixed the Live2D avatar
(which crashed on load), hardened the WebSocket reconnect, and added launcher
scripts. All paths below are relative to the `ai-desk-mate/` project folder.

---

### New startup files

| File | Purpose |
|------|---------|
| `start_desk_mate.bat` | One launcher for both servers. `start_desk_mate` → web mode; `start_desk_mate desktop` → Tauri overlay. Opens a **backend** and a **frontend** window (PowerShell), each streaming output to its window **and** teeing it to a log. |
| `start_desk_mate_desktop.bat` | Double-clickable launcher for the desktop overlay. Wraps `start_desk_mate.bat desktop` so the `desktop` argument can't be lost by double-clicking (Explorer passes no args, which would otherwise default to web mode). |

**Logs written on each run** (overwritten, project root):
- `deskmate_backend.log`
- `deskmate_frontend.log`

**Operating rule:** keep BOTH server windows open while using the app — the
overlay is a thin window that loads the Vite-served UI (:1420) and talks to the
backend (:8000); closing either breaks it ("Connecting…" / `ERR_CONNECTION_REFUSED`).

---

### Code changes

#### Backend
- **`backend/app/core/config.py`** — removed dead `websocket_port` and `api_port`
  fields from `AppConfig` (never read anywhere; the port is hardcoded to 8000 in
  `main.py`/`run.py` and the WebSocket is a route `/ws` on the same app).
- **`backend/data/config.yaml`** — removed the matching dead `websocket_port` /
  `api_port` keys.

#### Frontend — Live2D avatar rendering (was throwing on load)
The avatar loaded a crashing plugin path and a missing runtime. Four fixes:
- **`frontend/src/render/live2d.ts`** — import from `pixi-live2d-display/cubism4`
  instead of the bare `pixi-live2d-display` index (the bare index pulls in the
  Cubism **2** runtime and threw `Could not find Cubism 2 runtime`; the Hiyori
  model is Cubism **4** / `.moc3`).
- **`frontend/index.html`** — load the Live2D **Cubism 4 Core**
  (`/live2dcubismcore.min.js`) via a `<script>` before the app; the cubism4
  build requires it and it can't ship via npm (proprietary).
- **`frontend/public/live2d/hiyori/`** — moved the texture from
  `textures/hiyori_free_t08.2048/` up to `hiyori_free_t08.2048/` so the path
  matches what `model3.json` declares (was 404-ing → `Texture loading error`).
- **`frontend/src/render/live2d.ts`** — added `autoInteract: false` to
  `Live2DModel.from()`; pixi-live2d-display 0.4.0 wires pointer interaction via
  Pixi 6's `InteractionManager`, which Pixi 7 removed
  (`manager.on is not a function`). Lip sync is driven manually, so it isn't needed.

#### Frontend — WebSocket reconnect hardening
Symptom: the desktop overlay could sit on "Connecting…" forever if the backend
started slightly after the window.
- **`frontend/src/core/websocket.ts`**
  - Retries are now **unlimited** (was 10, then permanent give-up) with the
    backoff **capped at 5s**, so a late/restarted backend always recovers.
  - **`onerror` now also schedules a reconnect** (not just `onclose`) — the real
    fix: a webview can fire `error` without a following `close` on a failed
    initial connect, so nothing was retrying.
  - Reconnect scheduling is **idempotent** (one failed attempt firing both events
    can't stack timers) and `disconnect()` clears the pending timer.
  - Emits a `connecting` flag so the UI reflects "Connecting…" while retrying.
- **`frontend/src/App.vue`** — derives the tri-state
  (connected / connecting / disconnected) from the richer status message.

#### Tauri desktop config
- **`frontend/src-tauri/tauri.conf.json`** — changed `beforeDevCommand` /
  `beforeBuildCommand` from `pnpm dev` / `pnpm build` to `npm run dev` /
  `npm run build` (pnpm isn't installed; this used npm throughout).

---

### Assets added
- **`frontend/public/live2dcubismcore.min.js`** — Live2D Cubism 4 Core runtime,
  vendored from Live2D's official distribution (proprietary, under Live2D's
  Cubism Core license). Required for `.moc3` models; not distributable via npm.
- **`frontend/src-tauri/icons/`** — full icon set generated with
  `npm run tauri -- icon` (placeholder purple mark; regenerate from a 1024px PNG
  to rebrand). Windows embeds `icon.ico` into the exe, so these must exist to build.

---

### One-time environment setup performed
- **`backend/venv/`** — created from **Python 3.12** (the system `python` is 3.14
  and lacks the deps/wheels), then `pip install -r requirements.txt`. If deleted,
  rebuild with a 3.12 interpreter, not `python`.
- **`frontend/.npmrc`** — added `legacy-peer-deps=true`; pixi-live2d-display 0.4.0
  declares a strict Pixi 6 peer, but the project targets Pixi 7. Lets
  `npm install` succeed.
- **`frontend/node_modules/`** — installed via `npm install`.
- **`frontend/dist/`** — produced by `vite build` (also needed by `tauri build`).

---

### Notes / gotchas for next time
- **Python 3.12 only** for the backend — 3.14 breaks it.
- **Desktop first launch** compiles the Rust app (~1 min); cached after, launches
  in seconds.
- **Keep both server windows open**; use the double-click desktop launcher (or
  `start_desk_mate desktop`) — plain double-click of `start_desk_mate.bat` runs
  web mode.
- If a stray backend already holds **:8000**, the new backend window will note the
  port is in use, but the overlay still connects to whatever is serving it.
