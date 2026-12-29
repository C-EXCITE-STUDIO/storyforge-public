mod commands;

use commands::sidecar::SidecarState;
use commands::vault::VaultState;
use commands::git::GitState;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            if cfg!(debug_assertions) {
                app.handle().plugin(
                    tauri_plugin_log::Builder::default()
                        .level(log::LevelFilter::Info)
                        .build(),
                )?;
            }
            Ok(())
        })
        .manage(SidecarState::default())
        .manage(VaultState::default())
        .manage(GitState::default())
        .invoke_handler(tauri::generate_handler![
            // Sidecar lifecycle
            commands::sidecar::start_sidecar,
            commands::sidecar::stop_sidecar,
            commands::sidecar::get_sidecar_status,
            commands::sidecar::health_check,
            commands::sidecar::is_sidecar_alive,
            commands::sidecar::restart_sidecar,
            // Vault management
            commands::vault::open_vault,
            commands::vault::close_vault,
            commands::vault::list_vault_tree,
            commands::vault::read_vault_file,
            commands::vault::write_vault_file,
            commands::vault::create_vault_file,
            commands::vault::rename_vault_file,
            commands::vault::delete_vault_file,
            commands::vault::get_backlinks,
            commands::vault::rebuild_backlinks,
            // Git version control
            commands::git::git_init,
            commands::git::git_status,
            commands::git::git_commit,
            commands::git::git_log,
            commands::git::git_diff,
            commands::git::git_checkout_file,
            commands::git::git_branch_list,
            commands::git::git_branch_create,
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
