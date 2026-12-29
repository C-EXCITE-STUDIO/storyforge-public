<template>
  <div class="w-[260px] min-w-[220px] border-l border-border bg-surface flex flex-col overflow-hidden">
    <div class="flex items-center gap-1.5 px-3 py-2 border-b border-border text-[13px] font-semibold">
      <span class="flex-1">反向連結</span>
      <span v-if="links.length" class="text-[10px] px-1.5 py-px rounded-lg bg-accent/12 text-accent font-semibold">{{ links.length }}</span>
      <button class="bg-transparent border-none cursor-pointer text-muted-foreground text-sm px-1.5 py-0.5 hover:text-foreground" @click="$emit('close')" title="關閉">✕</button>
    </div>

    <div v-if="loading" class="text-center p-6 text-muted-foreground text-xs">搜尋中...</div>

    <div v-else-if="!links.length" class="text-center p-6 text-muted-foreground text-xs">
      無反向連結
    </div>

    <div v-else class="flex-1 overflow-y-auto py-1">
      <div
        v-for="link in links"
        :key="link.source_path"
        class="px-3 py-2 cursor-pointer border-b border-border/50 hover:bg-accent/5 transition-colors duration-150"
        @click="$emit('navigate', link.source_path)"
      >
        <div class="text-xs text-accent font-mono mb-1">{{ link.source_path }}</div>
        <div v-if="link.context" class="text-[11px] text-muted-foreground leading-relaxed">
          <span v-for="(segment, i) in highlightContext(link.context)" :key="i"
            :class="segment.highlight && 'bg-accent/15 text-accent rounded-sm px-0.5 font-semibold'"
          >{{ segment.text }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { isTauri } from '@/api/vaultLocal.js'

const props = defineProps({
  filePath: { type: String, default: '' }
})

const emit = defineEmits(['close', 'navigate'])

const loading = ref(false)
const links = ref([])

function highlightContext(text) {
  if (!text) return []
  const parts = []
  const re = /\[\[[^\]]+\]\]/g
  let last = 0
  let match
  while ((match = re.exec(text)) !== null) {
    if (match.index > last) {
      parts.push({ text: text.slice(last, match.index), highlight: false })
    }
    parts.push({ text: match[0], highlight: true })
    last = match.index + match[0].length
  }
  if (last < text.length) {
    parts.push({ text: text.slice(last), highlight: false })
  }
  return parts
}

async function loadBacklinks() {
  if (!props.filePath || !isTauri()) return
  loading.value = true
  try {
    const invoke = window.__TAURI__.core.invoke
    links.value = await invoke('get_backlinks', { path: props.filePath })
  } catch (err) {
    console.error('[Backlinks] Failed:', err)
    links.value = []
  } finally {
    loading.value = false
  }
}

watch(() => props.filePath, loadBacklinks)
onMounted(loadBacklinks)
</script>
