import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './assets/index.css'

// Import Vue Flow styles
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

// Global error handler to catch render crashes
app.config.errorHandler = (err, instance, info) => {
  console.error('[Vue Error]', info, err)
  const el = document.getElementById('app')
  if (el && !el.innerHTML.trim()) {
    el.innerHTML = `<div style="padding:40px;color:#c00;font-family:monospace">
      <h3>StoryForge 渲染錯誤</h3>
      <pre>${err.message}\n${err.stack?.split('\n').slice(0,3).join('\n')}</pre>
      <p>Info: ${info}</p>
      <a href="/" style="color:#00c">返回首頁</a>
    </div>`
  }
}

// Tauri sidecar auto-start
async function boot() {
  if (typeof window !== 'undefined' && window.__TAURI__) {
    const { invoke } = window.__TAURI__.core
    console.log('[Tauri] Starting sidecar...')
    try {
      let status
      try {
        status = await invoke('start_sidecar')
      } catch (firstError) {
        if (await invoke('is_sidecar_alive')) throw firstError
        await new Promise(resolve => setTimeout(resolve, 1500))
        status = await invoke('start_sidecar')
      }
      if (!status.running) throw new Error('引擎未就緒')
      let recovering = false
      const monitor = setInterval(async () => {
        if (recovering) return
        recovering = true
        try {
          if (!await invoke('is_sidecar_alive')) {
            await invoke('restart_sidecar')
            window.dispatchEvent(new Event('storyforge-recovered'))
          }
        } catch (error) {
          clearInterval(monitor)
          window.alert('引擎復原失敗，請重新開啟程式。' + String(error))
        } finally { recovering = false }
      }, 5000)
    } catch (err) {
      const root = document.getElementById('app')
      root.textContent = 'StoryForge 無法啟動。' + String(err)
      const retry = document.createElement('button')
      retry.textContent = '再試一次'
      retry.onclick = () => location.reload()
      root.appendChild(retry)
      return
    }
  }
  app.mount('#app')
}

boot()
