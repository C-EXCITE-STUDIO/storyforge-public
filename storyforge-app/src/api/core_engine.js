import service from './index'

// Network packets can split both UTF-8 characters and individual SSE records.
export async function readSceneEvents(body, onMessage) {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let pending = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      pending += decoder.decode(value, { stream: !done })
      const lines = pending.split('\n')
      pending = done ? '' : lines.pop()
      for (const line of lines) {
        if (line.startsWith('data:')) onMessage(JSON.parse(line.slice(5)))
      }
      if (done) return
    }
  } finally {
    reader.releaseLock()
  }
}

const BASE_URL = (typeof window !== 'undefined' && window.__TAURI__)
  ? 'http://127.0.0.1:5001'
  : (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001')

/**
 * 啟動場景流式生成
 */
export async function startSceneStream(data, onMessage, onError) {
  try {
    const response = await fetch(`${BASE_URL}/api/core_engine/scene/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })

    if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`)
    await readSceneEvents(response.body, onMessage)
  } catch (e) {
    if (onError) onError(e)
    else console.error('Streaming error:', e)
  }
}

/**
 * 執行單次迭代流式生成
 */
export async function iterateSceneStream(data, onMessage, onError) {
  try {
    const response = await fetch(`${BASE_URL}/api/core_engine/scene/iterate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })

    if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`)
    await readSceneEvents(response.body, onMessage)
  } catch (e) {
    if (onError) onError(e)
    else console.error('Streaming error:', e)
  }
}

/**
 * 列出場景
 */
export async function listScenes(projectId) {
  const res = await fetch(`${BASE_URL}/api/core_engine/scenes?project_id=${projectId}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const json = await res.json()
  return json.data || []
}

/**
 * 取得場景詳情
 */
export async function getSceneDetail(sceneId) {
  const res = await fetch(`${BASE_URL}/api/core_engine/scenes/${sceneId}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const json = await res.json()
  return json.data
}
