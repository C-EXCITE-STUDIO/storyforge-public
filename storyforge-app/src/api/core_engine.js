import service from './index'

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
    const reader = response.body.getReader()
    const decoder = new TextDecoder()

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      
      const chunk = decoder.decode(value, { stream: true })
      const lines = chunk.split('\n')
      
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const json = JSON.parse(line.slice(6))
            onMessage(json)
          } catch (e) { console.warn('Parse SSE error:', e) }
        }
      }
    }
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
    const reader = response.body.getReader()
    const decoder = new TextDecoder()

    while (true) {
      const { value, done } = await reader.read()
      if (done) break

      const chunk = decoder.decode(value, { stream: true })
      const lines = chunk.split('\n')

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const json = JSON.parse(line.slice(6))
            onMessage(json)
          } catch (e) { console.warn('Parse SSE error:', e) }
        }
      }
    }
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
