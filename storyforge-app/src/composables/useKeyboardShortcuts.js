import { onMounted, onBeforeUnmount } from 'vue'

/**
 * 全局快捷鍵 composable
 * 在 App 層級使用，監聽 keydown 事件分發動作。
 */
export function useKeyboardShortcuts(handlers = {}) {
  function onKeyDown(e) {
    const mod = e.ctrlKey || e.metaKey

    // Ctrl+S — 保存
    if (mod && e.key === 's') {
      e.preventDefault()
      handlers.save?.()
      return
    }

    // Ctrl+\ — 切換專注模式
    if (mod && e.key === '\\') {
      e.preventDefault()
      handlers.focusMode?.()
      return
    }

    // Ctrl+Shift+H — 切換歷史面板
    if (mod && e.shiftKey && e.key === 'H') {
      e.preventDefault()
      handlers.history?.()
      return
    }

    // Ctrl+Shift+P — 命令面板
    if (mod && e.shiftKey && e.key === 'P') {
      e.preventDefault()
      handlers.commandPalette?.()
      return
    }

    // F11 — 全屏（由 OS 處理，這裡不攔截）
  }

  onMounted(() => {
    window.addEventListener('keydown', onKeyDown)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('keydown', onKeyDown)
  })
}
