/**
 * Window dragging support for the Tauri desktop overlay.
 *
 * The overlay is a transparent, borderless, always-on-top window with no
 * title bar, so there is nothing to grab by default. This module lets the
 * user reposition the window by click-dragging anywhere on the avatar /
 * background area, using Tauri 2's `window.startDragging()` API
 * (`core:window:allow-start-dragging` is granted in
 * `src-tauri/capabilities/default.json`).
 *
 * Notes / limitations:
 * - `startDragging()` hands the drag off to the OS window manager, so the
 *   browser only sees the initial `mousedown`; no `mousemove`/`mouseup`
 *   bookkeeping is needed on our side.
 * - Interactive UI (chat panel, settings, buttons, inputs) must NOT trigger
 *   a drag, otherwise clicking those controls would move the window. We
 *   filter by checking whether the event target (or an ancestor) is an
 *   interactive element or opts out via `data-no-drag`.
 * - In web mode (plain browser, no Tauri) this module is a no-op.
 */

import { getCurrentWindow } from "@tauri-apps/api/window";

/** True when running inside a Tauri webview (vs. plain web mode). */
export function isTauri(): boolean {
  return "__TAURI_INTERNALS__" in window;
}

/** Selectors for elements that should never initiate a window drag. */
const NON_DRAGGABLE_SELECTOR = [
  "input",
  "textarea",
  "select",
  "button",
  "a",
  "[contenteditable]",
  "[data-no-drag]",
].join(",");

function isDragBlocked(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  return target.closest(NON_DRAGGABLE_SELECTOR) !== null;
}

/**
 * Install the click-drag-to-move handler on the whole document.
 * Returns a cleanup function that removes the listener.
 */
export function installWindowDrag(): () => void {
  if (!isTauri()) {
    // Web mode: nothing to drag.
    return () => {};
  }

  const appWindow = getCurrentWindow();

  const onMouseDown = (e: MouseEvent) => {
    // Primary (left) button only, single click, and not on interactive UI.
    if (e.buttons !== 1 || e.detail !== 1) return;
    if (isDragBlocked(e.target)) return;

    // Hand the drag off to the OS. Errors (e.g. missing permission) are
    // logged but non-fatal — the app keeps working, just without drag.
    appWindow.startDragging().catch((err: unknown) => {
      console.warn("[WindowDrag] startDragging failed:", err);
    });
  };

  document.addEventListener("mousedown", onMouseDown);
  return () => document.removeEventListener("mousedown", onMouseDown);
}
