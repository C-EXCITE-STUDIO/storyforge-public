use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Mutex;

// ── State ──

pub struct GitState {
    pub git_available: Mutex<bool>,
}

impl Default for GitState {
    fn default() -> Self {
        // Check if git is available on the system
        let available = Command::new("git")
            .arg("--version")
            .output()
            .map(|o| o.status.success())
            .unwrap_or(false);
        if available {
            log::info!("[Git] System git available");
        } else {
            log::warn!("[Git] System git not found, snapshot mode will be used");
        }
        Self {
            git_available: Mutex::new(available),
        }
    }
}

// ── Data Types ──

#[derive(Serialize, Deserialize, Clone)]
pub struct GitStatus {
    pub staged: Vec<String>,
    pub unstaged: Vec<String>,
    pub untracked: Vec<String>,
}

#[derive(Serialize, Deserialize, Clone)]
pub struct GitLogEntry {
    pub hash: String,
    pub short_hash: String,
    pub message: String,
    pub time: String,
    pub author: String,
}

#[derive(Serialize, Deserialize, Clone)]
pub struct GitBranch {
    pub name: String,
    pub is_current: bool,
}

#[derive(Serialize, Deserialize, Clone)]
pub struct GitInitResult {
    pub initialized: bool,
    pub mode: String,
}

// ── Helpers ──

fn run_git(vault_path: &std::path::Path, args: &[&str]) -> Result<String, String> {
    let output = Command::new("git")
        .current_dir(vault_path)
        .args(args)
        .output()
        .map_err(|e| format!("Failed to run git: {}", e))?;

    if output.status.success() {
        Ok(String::from_utf8_lossy(&output.stdout).trim().to_string())
    } else {
        let stderr = String::from_utf8_lossy(&output.stderr).trim().to_string();
        Err(if stderr.is_empty() {
            format!("git {} failed with status {}", args.join(" "), output.status)
        } else {
            stderr
        })
    }
}

fn is_git_available(state: &tauri::State<'_, GitState>) -> bool {
    *state.git_available.lock().unwrap()
}

// ── Snapshot Mode (fallback when git is not available) ──

fn snapshot_dir(vault_path: &std::path::Path) -> PathBuf {
    vault_path.join(".storyforge").join("snapshots")
}

fn save_snapshot(vault_path: &std::path::Path, message: &str) -> Result<(), String> {
    let snap_dir = snapshot_dir(vault_path);
    let timestamp = chrono::Local::now().format("%Y%m%d_%H%M%S").to_string();
    let dest = snap_dir.join(&timestamp);

    fs::create_dir_all(&dest).map_err(|e| format!("Failed to create snapshot dir: {}", e))?;

    // Copy all .md files
    copy_md_files_recursive(vault_path, &dest)?;

    // Write metadata
    let meta = format!("time: {}\nmessage: {}\n", timestamp, message);
    fs::write(dest.join(".snapshot-meta.yml"), &meta)
        .map_err(|e| format!("Failed to write snapshot meta: {}", e))?;

    // Cleanup old snapshots (keep last 50)
    cleanup_old_snapshots(&snap_dir, 50)?;

    Ok(())
}

fn copy_md_files_recursive(src: &std::path::Path, dest: &std::path::Path) -> Result<(), String> {
    let entries = fs::read_dir(src).map_err(|e| format!("Failed to read dir: {}", e))?;
    for entry in entries.flatten() {
        let name = entry.file_name().to_string_lossy().to_string();
        if name.starts_with('.') || name == ".storyforge" || name == ".obsidian" || name == ".git" {
            continue;
        }
        let src_path = entry.path();
        if src_path.is_dir() {
            let dest_sub = dest.join(&name);
            fs::create_dir_all(&dest_sub)
                .map_err(|e| format!("Failed to create dir: {}", e))?;
            copy_md_files_recursive(&src_path, &dest_sub)?;
        } else if name.ends_with(".md") {
            fs::copy(&src_path, dest.join(&name))
                .map_err(|e| format!("Failed to copy file: {}", e))?;
        }
    }
    Ok(())
}

fn cleanup_old_snapshots(snap_dir: &std::path::Path, keep: usize) -> Result<(), String> {
    let mut entries: Vec<_> = fs::read_dir(snap_dir)
        .map_err(|e| format!("Failed to read snapshot dir: {}", e))?
        .filter_map(|e| e.ok())
        .filter(|e| e.path().is_dir())
        .collect();
    entries.sort_by_key(|e| e.file_name());
    if entries.len() > keep {
        for entry in entries.iter().take(entries.len() - keep) {
            let _ = fs::remove_dir_all(entry.path());
        }
    }
    Ok(())
}

fn list_snapshots(snap_dir: &std::path::Path, limit: usize) -> Vec<GitLogEntry> {
    let mut entries: Vec<_> = fs::read_dir(snap_dir)
        .ok()
        .map(|dir| {
            dir.filter_map(|e| e.ok())
                .filter(|e| e.path().is_dir())
                .collect::<Vec<_>>()
        })
        .unwrap_or_default();
    entries.sort_by_key(|e| std::cmp::Reverse(e.file_name()));

    entries.iter().take(limit).map(|e| {
        let name = e.file_name().to_string_lossy().to_string();
        let meta_path = e.path().join(".snapshot-meta.yml");
        let meta = fs::read_to_string(&meta_path).unwrap_or_default();
        let message = meta.lines()
            .find(|l| l.starts_with("message: "))
            .map(|l| l.trim_start_matches("message: ").to_string())
            .unwrap_or_else(|| "snapshot".to_string());
        let time = meta.lines()
            .find(|l| l.starts_with("time: "))
            .map(|l| l.trim_start_matches("time: ").to_string())
            .unwrap_or_else(|| name.clone());
        GitLogEntry {
            hash: name.clone(),
            short_hash: name,
            message,
            time,
            author: "local".to_string(),
        }
    }).collect()
}

// ── Tauri Commands ──

#[tauri::command]
pub fn git_init(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
) -> Result<GitInitResult, String> {
    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    if is_git_available(&state) {
        // Initialize git repo
        let git_dir = vault_path.join(".git");
        if !git_dir.exists() {
            run_git(&vault_path, &["init"])?;
            log::info!("[Git] Initialized repo at {:?}", vault_path);
        }

        // Write .gitignore if not exists
        let gitignore = vault_path.join(".gitignore");
        if !gitignore.exists() {
            fs::write(&gitignore, ".storyforge/\n.obsidian/\n*.tmp\n")
                .map_err(|e| format!("Failed to write .gitignore: {}", e))?;
        }

        // Initial commit
        run_git(&vault_path, &["add", "-A"])?;
        let has_changes = !run_git(&vault_path, &["status", "--porcelain"])?.is_empty();
        if has_changes {
            run_git(&vault_path, &["commit", "-m", "Initial commit"])?;
        }

        Ok(GitInitResult {
            initialized: true,
            mode: "git".to_string(),
        })
    } else {
        // Snapshot mode
        let snap_dir = snapshot_dir(&vault_path);
        fs::create_dir_all(&snap_dir)
            .map_err(|e| format!("Failed to create snapshot dir: {}", e))?;
        save_snapshot(&vault_path, "Initial snapshot")?;
        log::info!("[Git] Snapshot mode initialized");
        Ok(GitInitResult {
            initialized: true,
            mode: "snapshot".to_string(),
        })
    }
}

#[tauri::command]
pub fn git_status(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
) -> Result<GitStatus, String> {
    if !is_git_available(&state) {
        return Ok(GitStatus {
            staged: vec![],
            unstaged: vec![],
            untracked: vec![],
        });
    }

    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let output = run_git(&vault_path, &["status", "--porcelain"])?;
    let mut staged = Vec::new();
    let mut unstaged = Vec::new();
    let mut untracked = Vec::new();

    for line in output.lines() {
        if line.len() < 4 {
            continue;
        }
        let x = line.chars().nth(0).unwrap_or(' ');
        let y = line.chars().nth(1).unwrap_or(' ');
        let path = line[3..].to_string();

        if y == '?' {
            untracked.push(path.clone());
        } else if x != ' ' && x != '?' {
            staged.push(path.clone());
        }
        if y != ' ' && y != '?' {
            unstaged.push(path);
        }
    }

    Ok(GitStatus {
        staged,
        unstaged,
        untracked,
    })
}

#[tauri::command]
pub fn git_commit(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
    message: String,
) -> Result<String, String> {
    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    if is_git_available(&state) {
        run_git(&vault_path, &["add", "-A"])?;
        let has_changes = !run_git(&vault_path, &["status", "--porcelain"])?.is_empty();
        if has_changes {
            run_git(&vault_path, &["commit", "-m", &message])?;
            log::info!("[Git] Committed: {}", message);
        }
        Ok(message)
    } else {
        save_snapshot(&vault_path, &message)?;
        log::info!("[Git] Snapshot saved: {}", message);
        Ok(format!("[snapshot] {}", message))
    }
}

#[tauri::command]
pub fn git_log(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
    limit: Option<usize>,
) -> Result<Vec<GitLogEntry>, String> {
    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let n = limit.unwrap_or(50);

    if is_git_available(&state) {
        let format = "--pretty=format:%H|%h|%s|%ai|%an";
        let output = run_git(&vault_path, &["log", format, "-n", &n.to_string()])?;
        let entries: Vec<GitLogEntry> = output
            .lines()
            .filter_map(|line| {
                let parts: Vec<&str> = line.splitn(5, '|').collect();
                if parts.len() == 5 {
                    Some(GitLogEntry {
                        hash: parts[0].to_string(),
                        short_hash: parts[1].to_string(),
                        message: parts[2].to_string(),
                        time: parts[3].to_string(),
                        author: parts[4].to_string(),
                    })
                } else {
                    None
                }
            })
            .collect();
        Ok(entries)
    } else {
        let snap_dir = snapshot_dir(&vault_path);
        Ok(list_snapshots(&snap_dir, n))
    }
}

#[tauri::command]
pub fn git_diff(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
    commit_hash: Option<String>,
) -> Result<String, String> {
    if !is_git_available(&state) {
        return Err("Diff not available in snapshot mode".to_string());
    }

    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    if let Some(hash) = commit_hash {
        run_git(&vault_path, &["diff", &hash, "HEAD"])
    } else {
        run_git(&vault_path, &["diff", "HEAD"])
    }
}

#[tauri::command]
pub fn git_checkout_file(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
    commit_hash: String,
    file_path: String,
) -> Result<(), String> {
    if !is_git_available(&state) {
        return Err("Checkout not available in snapshot mode".to_string());
    }

    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    run_git(&vault_path, &["checkout", &commit_hash, "--", &file_path])?;
    log::info!("[Git] Checked out {} from {}", file_path, commit_hash);
    Ok(())
}

#[tauri::command]
pub fn git_branch_list(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
) -> Result<Vec<GitBranch>, String> {
    if !is_git_available(&state) {
        return Ok(vec![GitBranch {
            name: "main".to_string(),
            is_current: true,
        }]);
    }

    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let output = run_git(&vault_path, &["branch"])?;
    let branches: Vec<GitBranch> = output
        .lines()
        .map(|line| {
            let is_current = line.starts_with('*');
            let name = line.trim_start_matches("* ").trim().to_string();
            GitBranch { name, is_current }
        })
        .collect();
    Ok(branches)
}

#[tauri::command]
pub fn git_branch_create(
    state: tauri::State<'_, GitState>,
    vault_state: tauri::State<'_, super::vault::VaultState>,
    name: String,
) -> Result<(), String> {
    if !is_git_available(&state) {
        return Err("Branch creation not available in snapshot mode".to_string());
    }

    let vault_path = vault_state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    run_git(&vault_path, &["checkout", "-b", &name])?;
    log::info!("[Git] Created branch: {}", name);
    Ok(())
}

// ── Auto-commit (called from vault write operations) ──

pub fn auto_commit(vault_path: &std::path::Path, file_path: &str, git_available: bool) {
    if !git_available {
        // Save snapshot in background
        let vp = vault_path.to_path_buf();
        let msg = format!("[auto] 編輯 {}", file_path);
        std::thread::spawn(move || {
            if let Err(e) = save_snapshot(&vp, &msg) {
                log::warn!("[Git] Snapshot failed: {}", e);
            }
        });
        return;
    }

    let vp = vault_path.to_path_buf();
    let msg = format!("[auto] 編輯 {}", file_path);
    std::thread::spawn(move || {
        if let Err(e) = run_git(&vp, &["add", "-A"]) {
            log::warn!("[Git] Auto-add failed: {}", e);
            return;
        }
        let has_changes = match run_git(&vp, &["status", "--porcelain"]) {
            Ok(s) => !s.is_empty(),
            Err(_) => return,
        };
        if has_changes {
            if let Err(e) = run_git(&vp, &["commit", "-m", &msg]) {
                // Possibly no changes to commit, ignore
                log::debug!("[Git] Auto-commit skipped: {}", e);
            }
        }
    });
}
