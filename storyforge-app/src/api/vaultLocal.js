/**
 * Vault Local API — Tauri invoke 封裝
 * 直接調用 Rust commands，不走 HTTP
 */

let invokeFn = null
let listenFn = null

function getInvoke() {
  if (!invokeFn && typeof window !== 'undefined' && window.__TAURI__) {
    invokeFn = window.__TAURI__.core.invoke
    listenFn = window.__TAURI__.event.listen
  }
  return invokeFn
}

export function isTauri() {
  return !!(typeof window !== 'undefined' && window.__TAURI__)
}

export async function openVault(path) {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('open_vault', { path })
}

export async function closeVault() {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('close_vault', {})
}

export async function listVaultTree() {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('list_vault_tree', {})
}

export async function readVaultFile(path) {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('read_vault_file', { path })
}

export async function writeVaultFile(path, content) {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('write_vault_file', { path, content })
}

export async function createVaultFile(path, template) {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('create_vault_file', { path, template: template || null })
}

export async function renameVaultFile(oldPath, newPath) {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('rename_vault_file', { oldPath, newPath })
}

export async function deleteVaultFile(path) {
  if (!isTauri()) throw new Error('Vault operations require Tauri environment')
  return getInvoke()('delete_vault_file', { path })
}

export async function onVaultChange(callback) {
  if (!isTauri() || !listenFn) return () => {}
  const unlisten = await listenFn('vault-change', (event) => {
    callback(event.payload)
  })
  return unlisten
}
