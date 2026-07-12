/**
 * Clean exit support for the Tauri desktop overlay.
 *
 * Exit paths:
 * 1. System tray "Quit" (handled in Rust, src-tauri/src/main.rs) — Rust asks
 *    the webview to run the same graceful shutdown via a "quit-requested"
 *    event before exiting the process.
 * 2. Ctrl+Q / Cmd+Q inside the window (handled here) — runs the graceful
 *    shutdown, then destroys the window, which ends the app (tray-triggered
 *    exit handles process teardown in Rust).
 *
 * Graceful shutdown:
 * - Best-effort POST to the backend's /api/shutdown endpoint so a backend
 *   started by the launcher scripts stops cleanly too. If the backend is
 *   unreachable (already stopped, web mode, etc.) this silently no-ops.
 * - Close the WebSocket without scheduling reconnects and release audio
 *   resources so nothing keeps running during teardown.
 *
 * Limitation: if the app was launched via start_desk_mate.bat, the two
 * PowerShell *console windows* remain open (they run with -NoExit); the
 * processes inside them (uvicorn backend, Vite dev server) are stopped or
 * left harmless. Fully closing those consoles would require changing the
 * launcher, which is out of scope here and documented in the CHANGELOG.
 */

import { getCurrentWindow } from "@tauri-apps/api/window";
import { listen } from "@tauri-apps/api/event";
import { invoke } from "@tauri-apps/api/core";
import { wsClient } from "./websocket";
import { audioManager } from "./audio";
import { isTauri } from "./windowDrag";

const BACKEND_SHUTDOWN_URL = "http://localhost:8000/api/shutdown";

let quitting = false;

/**
 * Signal the backend to stop and release frontend resources.
 * Safe to call multiple times; only the first call does work.
 */
export async function gracefulShutdown(): Promise<void> {
  if (quitting) return;
  quitting = true;

  // Stop audio and close the socket first so nothing fires during teardown.
  try {
    audioManager.dispose();
  } catch {
    /* ignore */
  }
  try {
    wsClient.disconnect();
  } catch {
    /* ignore */
  }

  // Best-effort backend shutdown; don't block quitting on a dead backend.
  try {
    await Promise.race([
      fetch(BACKEND_SHUTDOWN_URL, { method: "POST" }),
      new Promise((resolve) => setTimeout(resolve, 1500)),
    ]);
  } catch {
    /* backend already gone or unreachable — fine */
  }
}

/** Run the graceful shutdown, then exit the whole app via Rust. */
export async function quitApp(): Promise<void> {
  await gracefulShutdown();
  if (isTauri()) {
    try {
      // Custom command in src-tauri/src/main.rs; exits the process (and
      // removes the tray icon) after the frontend has cleaned up.
      await invoke("quit_app");
    } catch (err) {
      console.warn("[AppExit] quit_app invoke failed, closing window:", err);
      try {
        await getCurrentWindow().destroy();
      } catch {
        /* ignore */
      }
    }
  } else {
    window.close();
  }
}

/**
 * Install exit handling: the Ctrl+Q / Cmd+Q shortcut and the listener for
 * tray-initiated quit requests from Rust. Returns a cleanup function.
 */
export function installAppExit(): () => void {
  const onKeyDown = (e: KeyboardEvent) => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "q") {
      e.preventDefault();
      void quitApp();
    }
  };
  window.addEventListener("keydown", onKeyDown);

  // Tray "Quit" → Rust emits "quit-requested" → we clean up → Rust exits
  // after a short grace period (or immediately once we invoke quit_app).
  let unlistenQuit: (() => void) | null = null;
  if (isTauri()) {
    listen("quit-requested", () => {
      void quitApp();
    })
      .then((unlisten) => {
        unlistenQuit = unlisten;
      })
      .catch((err) => console.warn("[AppExit] Failed to listen for quit-requested:", err));
  }

  return () => {
    window.removeEventListener("keydown", onKeyDown);
    if (unlistenQuit) unlistenQuit();
  };
}
