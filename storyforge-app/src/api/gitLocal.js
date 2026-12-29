/**
 * Git Local API — Tauri invoke 封裝
 * 直接調用 Rust git commands
 */

function getInvoke() {
  if (typeof window !== 'undefined' && window.__TAURI__) {
    return window.__TAURI__.core.invoke
  }
  return null
}

export async function gitInit() {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_init', {})
}

export async function gitStatus() {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_status', {})
}

export async function gitCommit(message) {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_commit', { message })
}

export async function gitLog(limit) {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_log', { limit: limit || null })
}

export async function gitDiff(commitHash) {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_diff', { commitHash: commitHash || null })
}

export async function gitCheckoutFile(commitHash, filePath) {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_checkout_file', { commitHash, filePath })
}

export async function gitBranchList() {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_branch_list', {})
}

export async function gitBranchCreate(name) {
  const invoke = getInvoke()
  if (!invoke) throw new Error('Git operations require Tauri environment')
  return invoke('git_branch_create', { name })
}
