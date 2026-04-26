//! Tauri 2 entry point for the Kairos desktop shell.
//!
//! Two responsibilities:
//!
//!   1. Host the static-exported Next.js frontend in a native WebView.
//!
//!   2. Boot the FastAPI backend as a *sidecar* binary so the user
//!      gets a single double-click experience — no separate `uv run
//!      uvicorn` step. The sidecar is a PyInstaller-frozen build of
//!      `app.desktop_launcher` (see
//!      `src-tauri/scripts/build-sidecar.sh`).
//!
//! The sidecar is configured purely through environment variables so
//! the Python side stays oblivious to Tauri:
//!
//! * `KAIROS_HOST`        — `127.0.0.1`
//! * `KAIROS_PORT`        — `8765` by default; the renderer fetches
//!                          this port via the `api_base_url` command.
//! * `KAIROS_DB_PATH`     — `app_data_dir/kairos.db`
//! * `KAIROS_STORAGE_DIR` — `app_data_dir/storage`
//!
//! On window close we kill the child so we don't leak a Python
//! process if the user force-quits.

use std::sync::Mutex;

use tauri::{AppHandle, Manager, RunEvent, State, WindowEvent};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

/// Loopback port the bundled FastAPI backend listens on.  Hard-coded
/// so the static frontend bundle can refer to it without an extra
/// runtime round-trip; if the port is occupied on the user's machine
/// the sidecar will fail to bind and the `Load failed` toast will
/// reappear — at which point this can become a free-port lookup.
pub const KAIROS_API_PORT: u16 = 8765;

/// Wraps the running sidecar so we can kill it when the main window
/// closes. `Mutex<Option<_>>` because Tauri state must be `Send + Sync`
/// and the child handle is created lazily during `setup`.
struct ApiSidecar(Mutex<Option<CommandChild>>);

#[tauri::command]
fn app_info() -> serde_json::Value {
    serde_json::json!({
        "name": "Kairos",
        "version": env!("CARGO_PKG_VERSION"),
        "runtime": "tauri-2",
        "api_port": KAIROS_API_PORT,
    })
}

/// Renderer-facing helper so the static export doesn't have to bake
/// the port into JS.  `lib/api.ts` calls this at module init time.
#[tauri::command]
fn api_base_url() -> String {
    format!("http://127.0.0.1:{}", KAIROS_API_PORT)
}

fn start_sidecar(app: &AppHandle) -> Result<(), Box<dyn std::error::Error>> {
    // App-data dir is the OS-conventional writable location:
    //   macOS  ~/Library/Application Support/<bundle id>/
    //   Linux  $XDG_DATA_HOME/<bundle id>/
    //   Win    %APPDATA%\<bundle id>\
    let data_dir = app.path().app_data_dir()?;
    std::fs::create_dir_all(&data_dir)?;
    let db_path = data_dir.join("kairos.db");
    let storage_dir = data_dir.join("storage");
    std::fs::create_dir_all(&storage_dir)?;

    let command = app
        .shell()
        .sidecar("kairos-api")?
        .env("KAIROS_HOST", "127.0.0.1")
        .env("KAIROS_PORT", KAIROS_API_PORT.to_string())
        .env("KAIROS_DB_PATH", db_path.to_string_lossy().to_string())
        .env(
            "KAIROS_STORAGE_DIR",
            storage_dir.to_string_lossy().to_string(),
        );

    let (mut rx, child) = command.spawn()?;
    {
        let state: State<ApiSidecar> = app.state();
        *state.0.lock().expect("sidecar mutex poisoned") = Some(child);
    }

    // Drain the sidecar's stdout/stderr so its pipe buffers never
    // fill up. We just relay to our own stderr where Console.app /
    // journalctl can pick it up.
    tauri::async_runtime::spawn(async move {
        while let Some(event) = rx.recv().await {
            match event {
                CommandEvent::Stdout(line) => {
                    eprintln!(
                        "[kairos-api] {}",
                        String::from_utf8_lossy(&line).trim_end()
                    );
                }
                CommandEvent::Stderr(line) => {
                    eprintln!(
                        "[kairos-api] {}",
                        String::from_utf8_lossy(&line).trim_end()
                    );
                }
                CommandEvent::Terminated(payload) => {
                    eprintln!(
                        "[kairos-api] sidecar exited code={:?} signal={:?}",
                        payload.code, payload.signal
                    );
                    break;
                }
                _ => {}
            }
        }
    });

    Ok(())
}

fn stop_sidecar(app: &AppHandle) {
    let state: State<ApiSidecar> = app.state();
    let child = state
        .0
        .lock()
        .ok()
        .and_then(|mut guard| guard.take());
    if let Some(child) = child {
        let _ = child.kill();
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let context = tauri::generate_context!();
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .manage(ApiSidecar(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![app_info, api_base_url])
        .setup(|app| {
            // Start the FastAPI sidecar in the background. If it
            // fails to launch we still bring up the WebView — the
            // renderer surfaces the API failure as a toast which is
            // far more useful than a silent crash.
            if let Err(err) = start_sidecar(&app.handle()) {
                eprintln!("[kairos] failed to launch backend sidecar: {err}");
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { .. } = event {
                stop_sidecar(&window.app_handle());
            }
        })
        .build(context)
        .expect("error while building Kairos desktop shell");

    app.run(|app, event| {
        // Belt-and-braces: also kill the sidecar when the whole
        // process exits, in case the user kills the dock icon
        // without going through the window's close button.
        if let RunEvent::ExitRequested { .. } = event {
            stop_sidecar(app);
        }
    });
}
