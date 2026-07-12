# AI Desk Mate — Changelog

## 2026-07-12 — Get-it-running session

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
