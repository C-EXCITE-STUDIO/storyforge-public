use serde::{Deserialize, Serialize};
use std::path::PathBuf;
use std::process::Child;
use std::sync::Mutex;
use tauri::Manager;

pub struct SidecarState {
    pub child: Mutex<Option<Child>>,
    pub port: u16,
}

impl Default for SidecarState {
    fn default() -> Self {
        Self {
            child: Mutex::new(None),
            port: 5001,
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
        if sibling.is_file() {
            return Ok(sibling);
        }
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
    let plain_path = resource_dir.join("binaries").join("storyforge-engine.exe");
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

    if is_sidecar_alive(state.clone()) {
        return Ok(SidecarStatus {
            running: true,
            port,
        });
    }
    let path = resolve_sidecar_path(&app)?;
    let home = match std::env::var_os("STORYFORGE_HOME") {
        Some(path) => PathBuf::from(path),
        None => app.path().app_data_dir().map_err(|e| e.to_string())?,
    };
    std::fs::create_dir_all(&home).map_err(|e| e.to_string())?;
    let instance = uuid::Uuid::new_v4().to_string();
    {
        let mut slot = state.child.lock().unwrap();
        if slot
            .as_mut()
            .is_some_and(|c| matches!(c.try_wait(), Ok(None)))
        {
            return Err("引擎正在啟動".into());
        }
        std::net::TcpListener::bind(("127.0.0.1", port))
            .map_err(|_| format!("本機連接埠 {port} 正由其他程式使用"))?;
        let mut cmd = std::process::Command::new(path);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            cmd.creation_flags(0x08000000);
        }
        let child = cmd
            .env("STORYFORGE_HOME", &home)
            .env("DB_PATH", home.join("storyforge.db"))
            .env("STORYFORGE_INSTANCE", &instance)
            .env("STORYFORGE_DESKTOP_PID", std::process::id().to_string())
            .args(["--port", &port.to_string()])
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .spawn()
            .map_err(|e| format!("無法啟動引擎: {e}"))?;
        *slot = Some(child);
    }
    let client = reqwest::Client::builder()
        .no_proxy()
        .build()
        .map_err(|e| e.to_string())?;
    let url = format!("http://127.0.0.1:{port}/desktop-ready");
    for _ in 0..180 {
        tokio::time::sleep(tokio::time::Duration::from_millis(500)).await;
        if !is_sidecar_alive(state.clone()) {
            return Err("引擎啟動中斷，請檢查資料目錄及可用空間".into());
        }
        if let Ok(resp) = client
            .get(&url)
            .timeout(std::time::Duration::from_secs(2))
            .send()
            .await
        {
            if let Ok(body) = resp.json::<serde_json::Value>().await {
                if body["instance"].as_str() == Some(instance.as_str()) {
                    return Ok(SidecarStatus {
                        running: true,
                        port,
                    });
                }
            }
        }
    }
    let _ = stop_sidecar(state).await;
    Err("引擎啟動逾時".into())
}

#[tauri::command]
pub async fn stop_sidecar(state: tauri::State<'_, SidecarState>) -> Result<SidecarStatus, String> {
    let mut child_lock = state.child.lock().unwrap();
    if let Some(mut child) = child_lock.take() {
        if matches!(child.try_wait(), Ok(None)) {
            #[cfg(windows)]
            {
                use std::os::windows::process::CommandExt;
                let _ = std::process::Command::new("taskkill.exe")
                    .creation_flags(0x08000000)
                    .args(["/PID", &child.id().to_string(), "/T", "/F"])
                    .status();
            }
            if matches!(child.try_wait(), Ok(None)) {
                child.kill().map_err(|e| e.to_string())?;
            }
            let _ = child.wait();
        }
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
    stop_sidecar(state.clone()).await?;
    start_sidecar(app, state).await
}
