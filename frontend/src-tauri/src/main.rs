// Prevents additional console window on Windows in release
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::{
    menu::{Menu, MenuItem},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    Emitter, Manager,
};

/// Exit the whole app. Invoked from the frontend after it has finished its
/// graceful shutdown (backend /api/shutdown signalled, WebSocket closed,
/// audio released). `app.exit(0)` also removes the tray icon.
#[tauri::command]
fn quit_app(app: tauri::AppHandle) {
    app.exit(0);
}

/// Toggle visibility of the main overlay window (tray "Show/Hide").
fn toggle_main_window(app: &tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        match window.is_visible() {
            Ok(true) => {
                let _ = window.hide();
            }
            _ => {
                let _ = window.show();
                let _ = window.set_focus();
            }
        }
    }
}

/// Ask the frontend to run its graceful shutdown, then force-exit as a
/// fallback in case the webview never responds (e.g. it crashed).
fn request_quit(app: &tauri::AppHandle) {
    // The frontend listens for this event, cleans up (signals the backend
    // to stop, closes the WebSocket, releases audio), then invokes the
    // `quit_app` command which exits immediately.
    let emitted = app.emit("quit-requested", ()).is_ok();

    // Fallback: if the event couldn't be delivered, or the frontend doesn't
    // call back within 3 seconds, exit anyway so "Quit" always works.
    if !emitted {
        app.exit(0);
        return;
    }
    let handle = app.clone();
    std::thread::spawn(move || {
        std::thread::sleep(std::time::Duration::from_secs(3));
        handle.exit(0);
    });
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .invoke_handler(tauri::generate_handler![quit_app])
        .setup(|app| {
            // --- System tray with Show/Hide, Settings, and Quit ---
            let show_hide_i =
                MenuItem::with_id(app, "show_hide", "Show/Hide", true, None::<&str>)?;
            let settings_i =
                MenuItem::with_id(app, "settings", "Settings", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_hide_i, &settings_i, &quit_i])?;

            let _tray = TrayIconBuilder::with_id("main-tray")
                .icon(app.default_window_icon().unwrap().clone())
                .tooltip("AI Desk Mate")
                .menu(&menu)
                // Left click toggles the overlay; right click opens the menu
                // (the default), so don't pop the menu on left click.
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "quit" => request_quit(app),
                    "show_hide" => toggle_main_window(app),
                    "settings" => {
                        // Make sure the window is visible, then ask the
                        // frontend to open its settings panel.
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.set_focus();
                        }
                        let _ = app.emit("open-settings", ());
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        toggle_main_window(tray.app_handle());
                    }
                })
                .build(app)?;

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
