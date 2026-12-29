use notify::{Config, Event, EventKind, RecommendedWatcher, RecursiveMode, Watcher};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use tauri::Emitter;

// ── State ──

pub struct VaultState {
    pub vault_path: Mutex<Option<PathBuf>>,
    pub watcher: Mutex<Option<RecommendedWatcher>>,
    pub backlink_index: Mutex<HashMap<String, Vec<BacklinkEntry>>>,
}

impl Default for VaultState {
    fn default() -> Self {
        Self {
            vault_path: Mutex::new(None),
            watcher: Mutex::new(None),
            backlink_index: Mutex::new(HashMap::new()),
        }
    }
}

// ── Data Types ──

#[derive(Serialize, Deserialize, Clone)]
pub struct VaultStatus {
    pub open: bool,
    pub vault_path: Option<String>,
}

#[derive(Serialize, Deserialize, Clone)]
pub struct VaultNode {
    pub name: String,
    pub path: String,
    pub category: Option<String>,
    pub modified: Option<String>,
    pub children: Vec<VaultNode>,
    #[serde(rename = "type")]
    pub node_type_field: String,
}

#[derive(Serialize, Deserialize, Clone)]
pub struct VaultFileContent {
    pub content: String,
    pub metadata: HashMap<String, serde_yaml::Value>,
    pub modified: Option<String>,
}

#[derive(Serialize, Deserialize, Clone)]
pub struct VaultChangeEvent {
    pub event_type: String,
    pub path: String,
    pub timestamp: String,
}

// ── Directory Aliases (mirrors Python VaultScanner) ──

fn get_directory_aliases() -> HashMap<&'static str, &'static str> {
    let mut m = HashMap::new();
    // v0.1-draft numbered
    m.insert("01_Character", "character");
    m.insert("02_Location", "location");
    m.insert("03_Faction", "faction");
    m.insert("04_Event", "event");
    m.insert("05_WorldLaw", "world_law");
    m.insert("06_StoryProp", "story_prop");
    m.insert("07_Relationship", "relationship");
    m.insert("08_Timeline", "timeline");
    m.insert("08_Chapter", "chapter");
    // Chinese (Traditional)
    m.insert("01_角色", "character");
    m.insert("角色", "character");
    m.insert("人物", "character");
    m.insert("02_地點", "location");
    m.insert("地點", "location");
    m.insert("場景", "location");
    m.insert("世界觀", "location");
    m.insert("設定", "location");
    m.insert("03_勢力", "faction");
    m.insert("勢力", "faction");
    m.insert("組織", "faction");
    m.insert("04_事件", "event");
    m.insert("事件", "event");
    m.insert("05_世界法則", "world_law");
    m.insert("法則", "world_law");
    m.insert("規則", "world_law");
    m.insert("06_道具", "story_prop");
    m.insert("道具", "item");
    m.insert("物品", "item");
    m.insert("07_關係", "relationship");
    m.insert("08_時間線", "timeline");
    m.insert("章節", "chapter");
    m.insert("章节", "chapter");
    m.insert("大綱", "outline");
    m.insert("大纲", "outline");
    m.insert("研究", "research");
    m.insert("04_研究", "research");
    m.insert("靈感", "research");
    m.insert("參考資料", "research");
    m.insert("參考", "research");
    // Legacy
    m.insert("setting", "location");
    m.insert("rule", "world_law");
    m
}

fn categorize_directory(dir_name: &str) -> Option<String> {
    let aliases = get_directory_aliases();
    aliases.get(dir_name).map(|s| s.to_string())
}

/// Categorize a file based on its parent directory and frontmatter type field.
fn categorize_file(relative_path: &str, metadata: &HashMap<String, serde_yaml::Value>) -> String {
    // 1. Check frontmatter "type" field
    if let Some(serde_yaml::Value::String(t)) = metadata.get("type") {
        return t.clone();
    }

    // 2. Check parent directory aliases
    let path = Path::new(relative_path);
    for ancestor in path.ancestors() {
        if let Some(dir_name) = ancestor.file_name().and_then(|n| n.to_str()) {
            if let Some(cat) = categorize_directory(dir_name) {
                return cat;
            }
        }
    }

    "other".to_string()
}

// ── Frontmatter Parsing ──

fn parse_frontmatter(text: &str) -> (HashMap<String, serde_yaml::Value>, String) {
    let trimmed = text.trim_start();
    if !trimmed.starts_with("---") {
        return (HashMap::new(), text.to_string());
    }

    // Find closing ---
    let after_first = &trimmed[3..];
    let rest = after_first.trim_start_matches(['\r', '\n']);
    if let Some(end_pos) = rest.find("\n---") {
        let yaml_str = &rest[..end_pos];
        let content_start = end_pos + 4; // skip \n---
        let content = rest[content_start..].trim_start_matches(['\r', '\n']).to_string();

        match serde_yaml::from_str(yaml_str) {
            Ok(metadata) => (metadata, content),
            Err(_) => (HashMap::new(), text.to_string()),
        }
    } else {
        (HashMap::new(), text.to_string())
    }
}

// ── File Tree Building ──

fn should_skip(name: &str) -> bool {
    name.starts_with('.')
        || name == ".obsidian"
        || name == ".storyforge"
        || name == ".git"
        || name == ".trash"
}

fn build_tree(vault_path: &Path, current_dir: &Path) -> Result<Vec<VaultNode>, String> {
    let mut nodes: Vec<VaultNode> = Vec::new();

    let entries: Vec<_> = fs::read_dir(current_dir)
        .map_err(|e| format!("Failed to read dir {:?}: {}", current_dir, e))?
        .filter_map(|e| e.ok())
        .collect();

    // Separate dirs and files, sort each
    let mut dirs: Vec<_> = entries
        .iter()
        .filter(|e| e.path().is_dir())
        .filter(|e| {
            e.file_name()
                .to_str()
                .map(|n| !should_skip(n))
                .unwrap_or(false)
        })
        .collect();
    let mut files: Vec<_> = entries
        .iter()
        .filter(|e| e.path().is_file())
        .filter(|e| {
            e.path()
                .extension()
                .and_then(|ext| ext.to_str())
                .map(|ext| ext == "md")
                .unwrap_or(false)
        })
        .collect();

    dirs.sort_by_key(|e| e.file_name());
    files.sort_by_key(|e| e.file_name());

    // Directories first
    for entry in &dirs {
        let name = entry
            .file_name()
            .to_str()
            .unwrap_or("?")
            .to_string();
        let rel = current_dir
            .strip_prefix(vault_path)
            .unwrap_or(current_dir)
            .join(&name)
            .to_string_lossy()
            .replace('\\', "/");

        let category = categorize_directory(&name);
        let children = build_tree(vault_path, &entry.path())?;

        nodes.push(VaultNode {
            name,
            path: rel,
            category,
            modified: None,
            children,
            node_type_field: "directory".to_string(),
        });
    }

    // Files
    for entry in &files {
        let name = entry
            .file_name()
            .to_str()
            .unwrap_or("?")
            .to_string();
        let rel = current_dir
            .strip_prefix(vault_path)
            .unwrap_or(current_dir)
            .join(&name)
            .to_string_lossy()
            .replace('\\', "/");

        // Try to read frontmatter for categorization
        let category = if let Ok(content) = fs::read_to_string(entry.path()) {
            let (metadata, _) = parse_frontmatter(&content);
            Some(categorize_file(&rel, &metadata))
        } else {
            None
        };

        let modified = entry
            .metadata()
            .ok()
            .and_then(|m| m.modified().ok())
            .map(|t| {
                let dt: chrono::DateTime<chrono::Local> = t.into();
                dt.format("%Y-%m-%d %H:%M:%S").to_string()
            });

        nodes.push(VaultNode {
            name,
            path: rel,
            category,
            modified,
            children: vec![],
            node_type_field: "file".to_string(),
        });
    }

    Ok(nodes)
}

// ── Tauri Commands ──

#[tauri::command]
pub fn open_vault(
    app: tauri::AppHandle,
    state: tauri::State<'_, VaultState>,
    path: String,
) -> Result<VaultStatus, String> {
    let vault_path = PathBuf::from(&path);
    if !vault_path.exists() || !vault_path.is_dir() {
        return Err(format!("Vault path does not exist or is not a directory: {}", path));
    }

    // Store vault path
    *state.vault_path.lock().unwrap() = Some(vault_path.clone());
    log::info!("[Vault] Opened: {:?}", vault_path);

    // Start file watcher
    start_watcher(&app, &state, &vault_path)?;

    Ok(VaultStatus {
        open: true,
        vault_path: Some(vault_path.to_string_lossy().replace('\\', "/")),
    })
}

#[tauri::command]
pub fn close_vault(state: tauri::State<'_, VaultState>) -> Result<VaultStatus, String> {
    // Stop watcher by dropping it
    *state.watcher.lock().unwrap() = None;
    log::info!("[Vault] Watcher stopped");

    *state.vault_path.lock().unwrap() = None;
    log::info!("[Vault] Closed");
    Ok(VaultStatus {
        open: false,
        vault_path: None,
    })
}

#[tauri::command]
pub fn list_vault_tree(state: tauri::State<'_, VaultState>) -> Result<Vec<VaultNode>, String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    build_tree(&vault_path, &vault_path)
}

#[tauri::command]
pub fn read_vault_file(
    state: tauri::State<'_, VaultState>,
    path: String,
) -> Result<VaultFileContent, String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let file_path = vault_path.join(&path);
    if !file_path.exists() {
        return Err(format!("File not found: {}", path));
    }
    if !file_path.is_file() {
        return Err(format!("Not a file: {}", path));
    }

    // Security: ensure the path doesn't escape vault
    let canonical = file_path
        .canonicalize()
        .map_err(|e| format!("Cannot resolve path: {}", e))?;
    let vault_canonical = vault_path
        .canonicalize()
        .map_err(|e| format!("Cannot resolve vault path: {}", e))?;
    if !canonical.starts_with(&vault_canonical) {
        return Err("Path traversal detected".to_string());
    }

    let raw = fs::read_to_string(&canonical)
        .map_err(|e| format!("Failed to read file: {}", e))?;
    let (metadata, content) = parse_frontmatter(&raw);

    let modified = fs::metadata(&canonical)
        .ok()
        .and_then(|m| m.modified().ok())
        .map(|t| {
            let dt: chrono::DateTime<chrono::Local> = t.into();
            dt.format("%Y-%m-%d %H:%M:%S").to_string()
        });

    Ok(VaultFileContent {
        content,
        metadata,
        modified,
    })
}

#[tauri::command]
pub fn write_vault_file(
    state: tauri::State<'_, VaultState>,
    git_state: tauri::State<'_, super::git::GitState>,
    path: String,
    content: String,
) -> Result<(), String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let file_path = vault_path.join(&path);

    // Security check
    let parent = file_path
        .parent()
        .ok_or("Invalid path")?;
    if !parent.exists() {
        fs::create_dir_all(parent)
            .map_err(|e| format!("Failed to create parent dir: {}", e))?;
    }

    let canonical = file_path
        .canonicalize()
        .or_else(|_| {
            // File doesn't exist yet, check parent
            parent
                .canonicalize()
                .map(|p| p.join(file_path.file_name().unwrap()))
        })
        .map_err(|e| format!("Cannot resolve path: {}", e))?;
    let vault_canonical = vault_path
        .canonicalize()
        .map_err(|e| format!("Cannot resolve vault path: {}", e))?;
    if !canonical.starts_with(&vault_canonical) {
        return Err("Path traversal detected".to_string());
    }

    // Atomic write: write to .tmp then rename to avoid corruption on crash
    let tmp_path = canonical.with_extension("md.tmp");
    fs::write(&tmp_path, &content)
        .map_err(|e| format!("Failed to write temp file: {}", e))?;
    fs::rename(&tmp_path, &canonical)
        .map_err(|e| {
            // Clean up temp file on rename failure
            let _ = fs::remove_file(&tmp_path);
            format!("Failed to rename temp file: {}", e)
        })?;

    // Auto-commit / snapshot
    let git_available = *git_state.git_available.lock().unwrap();
    super::git::auto_commit(&vault_path, &path, git_available);

    log::info!("[Vault] Written (atomic): {}", path);
    Ok(())
}

#[tauri::command]
pub fn create_vault_file(
    state: tauri::State<'_, VaultState>,
    path: String,
    template: Option<String>,
) -> Result<VaultNode, String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let file_path = vault_path.join(&path);
    if file_path.exists() {
        return Err(format!("File already exists: {}", path));
    }

    let parent = file_path.parent().ok_or("Invalid path")?;
    if !parent.exists() {
        fs::create_dir_all(parent)
            .map_err(|e| format!("Failed to create parent dir: {}", e))?;
    }

    let content = template.unwrap_or_default();
    fs::write(&file_path, &content)
        .map_err(|e| format!("Failed to create file: {}", e))?;

    let name = file_path
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("?")
        .to_string();
    let rel = path.replace('\\', "/");

    let (metadata, _) = parse_frontmatter(&content);
    let category = Some(categorize_file(&rel, &metadata));

    log::info!("[Vault] Created: {}", rel);

    Ok(VaultNode {
        name,
        path: rel,
        category,
        modified: Some(
            chrono::Local::now().format("%Y-%m-%d %H:%M:%S").to_string(),
        ),
        children: vec![],
        node_type_field: "file".to_string(),
    })
}

#[tauri::command]
pub fn rename_vault_file(
    state: tauri::State<'_, VaultState>,
    old_path: String,
    new_path: String,
) -> Result<(), String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let src = vault_path.join(&old_path);
    let dst = vault_path.join(&new_path);

    if !src.exists() {
        return Err(format!("Source not found: {}", old_path));
    }
    if dst.exists() {
        return Err(format!("Destination already exists: {}", new_path));
    }

    // Create parent dir if needed
    if let Some(parent) = dst.parent() {
        if !parent.exists() {
            fs::create_dir_all(parent)
                .map_err(|e| format!("Failed to create parent dir: {}", e))?;
        }
    }

    fs::rename(&src, &dst)
        .map_err(|e| format!("Failed to rename: {}", e))?;

    log::info!("[Vault] Renamed: {} → {}", old_path, new_path);
    Ok(())
}

#[tauri::command]
pub fn delete_vault_file(
    state: tauri::State<'_, VaultState>,
    path: String,
) -> Result<(), String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let file_path = vault_path.join(&path);
    if !file_path.exists() {
        return Err(format!("File not found: {}", path));
    }

    fs::remove_file(&file_path)
        .map_err(|e| format!("Failed to delete file: {}", e))?;

    log::info!("[Vault] Deleted: {}", path);
    Ok(())
}

// ── File Watcher ──

fn start_watcher(
    app: &tauri::AppHandle,
    state: &tauri::State<'_, VaultState>,
    vault_path: &Path,
) -> Result<(), String> {
    let app_handle = app.clone();
    let vault = vault_path.to_path_buf();

    let mut watcher = RecommendedWatcher::new(
        move |res: Result<Event, notify::Error>| {
            let event = match res {
                Ok(e) => e,
                Err(_) => return,
            };

            let event_type = match event.kind {
                EventKind::Create(_) => "create",
                EventKind::Modify(_) => "modify",
                EventKind::Remove(_) => "remove",
                _ => return,
            };

            for p in &event.paths {
                // Only .md files
                if p.extension().and_then(|e| e.to_str()) != Some("md") {
                    continue;
                }

                // Skip hidden/obsidian/storyforge dirs
                let mut skip = false;
                for comp in p.components() {
                    if let Some(name) = comp.as_os_str().to_str() {
                        if should_skip(name) {
                            skip = true;
                            break;
                        }
                    }
                }
                if skip {
                    continue;
                }

                let rel = p
                    .strip_prefix(&vault)
                    .unwrap_or(p)
                    .to_string_lossy()
                    .replace('\\', "/");

                let change = VaultChangeEvent {
                    event_type: event_type.to_string(),
                    path: rel,
                    timestamp: chrono::Local::now().format("%Y-%m-%d %H:%M:%S").to_string(),
                };

                let _ = app_handle.emit("vault-change", &change);
            }
        },
        Config::default(),
    )
    .map_err(|e| format!("Failed to create watcher: {}", e))?;

    watcher
        .watch(vault_path, RecursiveMode::Recursive)
        .map_err(|e| format!("Failed to start watching: {}", e))?;

    log::info!("[Vault] Watcher started on {:?}", vault_path);

    *state.watcher.lock().unwrap() = Some(watcher);
    Ok(())
}

// ── Backlink Index ──

#[derive(Serialize, Deserialize, Clone)]
pub struct BacklinkEntry {
    pub source_path: String,
    pub context: String,
}

fn extract_wikilinks(content: &str) -> Vec<String> {
    static RE: std::sync::OnceLock<regex::Regex> = std::sync::OnceLock::new();
    let re = RE.get_or_init(|| regex::Regex::new(r"\[\[[^\]]+\]\]").unwrap());
    re.find_iter(content)
        .map(|m| {
            let inner = m.as_str();
            let s = inner
                .trim_start_matches("[[")
                .trim_end_matches("]]");
            s.split('|').next().unwrap_or(s).trim().to_string()
        })
        .collect()
}

fn rebuild_backlink_index(
    vault_path: &Path,
    index: &mut HashMap<String, Vec<BacklinkEntry>>,
) {
    index.clear();
    let md_files = walkdir::WalkDir::new(vault_path)
        .into_iter()
        .filter_map(|e| e.ok())
        .filter(|e| e.path().extension().and_then(|x| x.to_str()) == Some("md"));

    for entry in md_files {
        let path = entry.path();
        let mut skip = false;
        for comp in path.components() {
            if let Some(name) = comp.as_os_str().to_str() {
                if should_skip(name) { skip = true; break; }
            }
        }
        if skip { continue; }

        let rel = path.strip_prefix(vault_path).unwrap_or(path)
            .to_string_lossy().replace('\\', "/");

        let content = match fs::read_to_string(path) {
            Ok(c) => c,
            Err(_) => continue,
        };

        let links = extract_wikilinks(&content);
        for link in links {
            // Normalize: try to match with or without .md
            let target = if link.ends_with(".md") { link.clone() } else { format!("{}.md", link) };
            // Also try without path prefix matching
            let target_name = link.trim_end_matches(".md").to_string();

            // Find context around the link
            let ctx = content.lines()
                .find(|l| l.contains(&format!("[[{}]]", link)))
                .map(|l| {
                    let trimmed = l.trim();
                    if trimmed.len() > 80 {
                        format!("{}...", &trimmed[..80])
                    } else {
                        trimmed.to_string()
                    }
                })
                .unwrap_or_default();

            let entry = BacklinkEntry {
                source_path: rel.clone(),
                context: ctx,
            };

            // Index under both full path and name-only
            index.entry(target.clone()).or_default().push(entry.clone());
            if target != target_name {
                index.entry(format!("{}.md", target_name)).or_default().push(entry.clone());
            }
        }
    }
}

#[tauri::command]
pub fn get_backlinks(
    state: tauri::State<'_, VaultState>,
    path: String,
) -> Result<Vec<BacklinkEntry>, String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    // Check if index is empty, rebuild if needed
    {
        let index = state.backlink_index.lock().unwrap();
        if index.is_empty() {
            drop(index);
            let mut index = state.backlink_index.lock().unwrap();
            rebuild_backlink_index(&vault_path, &mut index);
        }
    }

    let index = state.backlink_index.lock().unwrap();

    // Try exact path match, then filename-only match
    if let Some(entries) = index.get(&path) {
        return Ok(entries.clone());
    }
    // Try just the filename
    let name = path.rsplit('/').next().unwrap_or(&path).to_string();
    if let Some(entries) = index.get(&name) {
        return Ok(entries.clone());
    }
    Ok(vec![])
}

#[tauri::command]
pub fn rebuild_backlinks(
    state: tauri::State<'_, VaultState>,
) -> Result<usize, String> {
    let vault_path = state
        .vault_path
        .lock()
        .unwrap()
        .clone()
        .ok_or("Vault not opened")?;

    let mut index = state.backlink_index.lock().unwrap();
    rebuild_backlink_index(&vault_path, &mut index);
    log::info!("[Vault] Backlink index rebuilt: {} targets", index.len());
    Ok(index.len())
}
