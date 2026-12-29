use serde::{Deserialize, Serialize};
use std::path::PathBuf;
use std::process::Child;
use std::sync::Mutex;
use tauri::Manager;

pub struct SidecarState {
    pub child: Mutex<Option<Child>>,
    pub port: u16,
    pub session_id: Mutex<Option<String>>,
}

impl Default for SidecarState {
    fn default() -> Self {
        Self {
            child: Mutex::new(None),
            port: 5001,
            session_id: Mutex::new(None),
        }
    }
}

#[derive(Serialize, Deserialize, Clone)]
pub struct SidecarStatus {
    pub running: bool,
    pub port: u16,
}

fn resolve_sidecar_path(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    let resource_dir = app
        .path()
        .resource_dir()
        .map_err(|e| format!("Cannot resolve resource dir: {}", e))?;

    // Tauri places the external binary beside the installed executable.
    if let Ok(exe) = std::env::current_exe() {
        let sibling = exe.with_file_name("storyforge-engine.exe");
        if sibling.is_file() { return Ok(sibling); }
    }
    // Try MSVC triple first (default toolchain)
    let msvc_path = resource_dir
        .join("binaries")
        .join("storyforge-engine-x86_64-pc-windows-msvc.exe");
    if msvc_path.exists() {
        log::info!("[Sidecar] Found at MSVC path: {:?}", msvc_path);
        return Ok(msvc_path);
    }

    // Try GNU triple
    let gnu_path = resource_dir
        .join("binaries")
        .join("storyforge-engine-x86_64-pc-windows-gnu.exe");
    if gnu_path.exists() {
        log::info!("[Sidecar] Found at GNU path: {:?}", gnu_path);
        return Ok(gnu_path);
    }

    // Try without triple suffix
    let plain_path = resource_dir
        .join("binaries")
        .join("storyforge-engine.exe");
    if plain_path.exists() {
        log::info!("[Sidecar] Found at plain path: {:?}", plain_path);
        return Ok(plain_path);
    }

    // Try src-tauri/binaries/ as fallback (for dev mode)
    let src_path = resource_dir
        .join("..")
        .join("..")
        .join("binaries")
        .join("storyforge-engine-x86_64-pc-windows-msvc.exe");
    let src_path = src_path.canonicalize().unwrap_or(src_path);
    if src_path.exists() {
        log::info!("[Sidecar] Found at src path: {:?}", src_path);
        return Ok(src_path);
    }

    Err(format!(
        "Sidecar binary not found. Resource dir: {:?}",
        resource_dir
    ))
}

#[tauri::command]
pub async fn start_sidecar(
    app: tauri::AppHandle,
    state: tauri::State<'_, SidecarState>,
) -> Result<SidecarStatus, String> {
    let port = state.port;

    // Check if already running
    {
        let child = state.child.lock().unwrap();
        if child.is_some() {
            return Ok(SidecarStatus {
                running: true,
                port,
            });
        }
    }

    // Resolve the sidecar binary path
    let sidecar_path = resolve_sidecar_path(&app)?;
    log::info!("[Sidecar] Starting: {:?}", sidecar_path);

    // Start the sidecar process
    let home = app.path().app_data_dir().map_err(|e| e.to_string())?;
    std::fs::create_dir_all(&home).map_err(|e| e.to_string())?;
    let child = std::process::Command::new(&sidecar_path)
        .env("STORYFORGE_HOME", &home)
        .env("DB_PATH", home.join("storyforge.db"))
        .args(["--port", &port.to_string()])
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .map_err(|e| format!("Failed to spawn sidecar: {}", e))?;

    // Store the child process handle
    *state.child.lock().unwrap() = Some(child);
    log::info!("[Sidecar] Process spawned");

    // Wait for the sidecar to start accepting connections
    let client = reqwest::Client::new();
    let health_url = format!("http://127.0.0.1:{}/health", port);
    for i in 0..30 {
        tokio::time::sleep(tokio::time::Duration::from_millis(500)).await;
        match client
            .get(&health_url)
            .timeout(std::time::Duration::from_secs(2))
            .send()
            .await
        {
            Ok(resp) if resp.status().is_success() => {
                log::info!("[Sidecar] Health check passed on port {} (attempt {})", port, i + 1);
                return Ok(SidecarStatus {
                    running: true,
                    port,
                });
            }
            _ => {
                if i % 10 == 9 {
                    log::info!("[Sidecar] Still waiting for health check... (attempt {})", i + 1);
                }
            }
        }
    }

    log::warn!("[Sidecar] Started but health check did not pass within 15s");
    Ok(SidecarStatus {
        running: true,
        port,
    })
}

#[tauri::command]
pub async fn stop_sidecar(state: tauri::State<'_, SidecarState>) -> Result<SidecarStatus, String> {
    let mut child_lock = state.child.lock().unwrap();
    if let Some(mut child) = child_lock.take() {
        child.kill().map_err(|e| format!("Failed to kill sidecar: {}", e))?;
        log::info!("[Sidecar] Stopped");
    }
    Ok(SidecarStatus {
        running: false,
        port: state.port,
    })
}

#[tauri::command]
pub fn get_sidecar_status(state: tauri::State<'_, SidecarState>) -> Result<SidecarStatus, String> {
    let child = state.child.lock().unwrap();
    Ok(SidecarStatus {
        running: child.is_some(),
        port: state.port,
    })
}

#[tauri::command]
pub async fn health_check(port: u16) -> Result<serde_json::Value, String> {
    let url = format!("http://127.0.0.1:{}/health", port);
    let client = reqwest::Client::new();
    let resp = client
        .get(&url)
        .timeout(std::time::Duration::from_secs(5))
        .send()
        .await
        .map_err(|e| format!("Health check failed: {}", e))?;
    let body: serde_json::Value = resp
        .json()
        .await
        .map_err(|e| format!("Failed to parse health response: {}", e))?;
    Ok(body)
}

/// Check if sidecar process is still alive (non-zombie)
#[tauri::command]
pub fn is_sidecar_alive(state: tauri::State<'_, SidecarState>) -> bool {
    let mut child = state.child.lock().unwrap();
    if let Some(c) = child.as_mut() {
        // try_exit_status returns Ok(Some(status)) if exited, Ok(None) if still running
        match c.try_wait() {
            Ok(Some(_)) => false, // exited
            Ok(None) => true,     // still running
            Err(_) => false,
        }
    } else {
        false
    }
}

/// Restart sidecar after crash — preserves port and session state
#[tauri::command]
pub async fn restart_sidecar(
    app: tauri::AppHandle,
    state: tauri::State<'_, SidecarState>,
) -> Result<SidecarStatus, String> {
    log::info!("[Sidecar] Restarting...");

    // Kill existing if any
    {
        let mut child_lock = state.child.lock().unwrap();
        if let Some(mut c) = child_lock.take() {
            let _ = c.kill();
            let _ = c.wait(); // reap zombie
        }
    }

    // Preserve session_id for recovery
    let session_id = state.session_id.lock().unwrap().clone();

    // Start new process
    let sidecar_path = resolve_sidecar_path(&app)?;
    let port = state.port;

    let home = app.path().app_data_dir().map_err(|e| e.to_string())?;
    std::fs::create_dir_all(&home).map_err(|e| e.to_string())?;
    let child = std::process::Command::new(&sidecar_path)
        .env("STORYFORGE_HOME", &home)
        .env("DB_PATH", home.join("storyforge.db"))
        .args(["--port", &port.to_string()])
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .map_err(|e| format!("Failed to spawn sidecar: {}", e))?;

    *state.child.lock().unwrap() = Some(child);

    // Wait for health check
    let client = reqwest::Client::new();
    let health_url = format!("http://127.0.0.1:{}/health", port);
    for i in 0..20 {
        tokio::time::sleep(tokio::time::Duration::from_millis(500)).await;
        if client
            .get(&health_url)
            .timeout(std::time::Duration::from_secs(2))
            .send()
            .await
            .is_ok()
        {
            log::info!("[Sidecar] Restart successful (attempt {})", i + 1);

            // Restore session_id if available
            if let Some(sid) = session_id {
                *state.session_id.lock().unwrap() = Some(sid);
            }

            return Ok(SidecarStatus {
                running: true,
                port,
            });
        }
    }

    Err("Sidecar restart failed: health check timeout".to_string())
}
