import axios from 'axios'

// Detect Tauri environment
const isTauri = typeof window !== 'undefined' && window.__TAURI__ !== undefined

// In Tauri: sidecar runs on localhost; in browser dev: proxy or direct
const baseURL = isTauri
  ? 'http://127.0.0.1:5001'
  : (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001')

// 创建axios实例
const service = axios.create({
  baseURL,
  timeout: 300000, // 5分钟超时（本体生成可能需要较长时间）
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
service.interceptors.request.use(
  config => {
    return config
  },
  error => {
    console.error('Request error:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
service.interceptors.response.use(
  async response => {
    const res = response.data

    // 如果返回的状态码不是success，则抛出错误
    if (!res.success && res.success !== undefined) {
      const errorMsg = res.error || res.message || 'Unknown error'
      console.error('API Error:', errorMsg)

      // Notify user via Toast
      try {
        const { useProjectStore } = await import('../store/projectStore')
        const store = useProjectStore()
        store.addToast(errorMsg, 'error')
      } catch (e) { /* ignore store error */ }

      return Promise.reject(new Error(errorMsg))
    }

    return res
  },
  async error => {
    console.error('Response error:', error)
    let msg = '請求失敗，請稍後再試'

    // 处理超时
    if (error.code === 'ECONNABORTED' && error.message.includes('timeout')) {
      msg = '請求超時'
    } else if (error.message === 'Network Error') {
      msg = '網絡錯誤，請檢查連接'
    } else if (error.response?.data?.error) {
      msg = error.response.data.error
    }

    // Notify user via Toast
    try {
      const { useProjectStore } = await import('../store/projectStore')
      const store = useProjectStore()
      store.addToast(msg, 'error')
    } catch (e) { /* ignore store error */ }

    return Promise.reject(error)
  }
)

// 带重试的请求函数
export const requestWithRetry = async (requestFn, maxRetries = 3, delay = 1000) => {
  for (let i = 0; i < maxRetries; i++) {
    try {
      return await requestFn()
    } catch (error) {
      // A timed-out write may already have created a project or advanced a round.
      const status = error.response?.status
      if (error.config?.method !== 'get' || (status && status < 500) || i === maxRetries - 1) throw error

      console.warn(`Request failed, retrying (${i + 1}/${maxRetries})...`)
      await new Promise(resolve => setTimeout(resolve, delay * Math.pow(2, i)))
    }
  }
}

export default service
