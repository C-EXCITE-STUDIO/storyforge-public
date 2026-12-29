/**
 * API 調用工具 — 統一 timeout + retry + 離線提示
 */

const DEFAULT_TIMEOUT = 10000
const DEFAULT_RETRIES = 1
const RETRY_DELAY = 1500

export class ApiError extends Error {
  constructor(message, status, isOffline) {
    super(message)
    this.status = status
    this.isOffline = isOffline || false
  }
}

/**
 * 帶 timeout 和 retry 的 fetch 封裝
 */
export async function apiFetch(url, options = {}) {
  const {
    timeout = DEFAULT_TIMEOUT,
    retries = DEFAULT_RETRIES,
    ...fetchOpts
  } = options

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  fetchOpts.signal = controller.signal

  let lastError = null
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch(url, fetchOpts)
      clearTimeout(timer)

      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new ApiError(
          body.error || `HTTP ${res.status}`,
          res.status,
          false,
        )
      }
      return await res.json()
    } catch (err) {
      clearTimeout(timer)
      lastError = err

      const isOffline = err instanceof TypeError && err.message === 'Failed to fetch'
      if (isOffline) {
        throw new ApiError('後端連線中斷，請確認後端已啟動', 0, true)
      }

      if (err.name === 'AbortError') {
        throw new ApiError('請求超時，請稍後重試', 0, false)
      }

      if (err instanceof ApiError) throw err

      // Generic error on last attempt
      if (attempt < retries) {
        await new Promise(r => setTimeout(r, RETRY_DELAY))
      }
    }
  }
  throw lastError
}

/**
 * 簡易 fetch helper（向後兼容）
 */
export async function apiGet(url) {
  return apiFetch(url)
}

export async function apiPost(url, body) {
  return apiFetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}
