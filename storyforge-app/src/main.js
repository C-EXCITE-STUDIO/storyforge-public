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
      const status = await invoke('start_sidecar')
      console.log('[Sidecar] Started:', status)
    } catch (err) {
      console.error('[Sidecar] Failed to start:', err)
    }
  }
  app.mount('#app')
}

boot()
