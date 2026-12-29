<template>
  <Teleport to="body">
    <div v-if="visible" class="fixed inset-0 bg-black/25 flex justify-center pt-[15vh] z-[200]" @click.self="$emit('close')">
      <div class="w-[480px] max-h-[400px] flex flex-col p-0 overflow-hidden bg-surface border border-border rounded-xl">
        <input
          ref="inputRef"
          v-model="query"
          class="border-none border-b border-border px-4 py-3 text-sm bg-transparent text-foreground outline-none"
          placeholder="輸入命令..."
          @keydown.escape="$emit('close')"
          @keydown.enter="executeSelected"
          @keydown.down.prevent="selectNext"
          @keydown.up.prevent="selectPrev"
        />
        <div class="overflow-y-auto p-1" v-if="filtered.length">
          <button
            v-for="(cmd, i) in filtered"
            :key="cmd.id"
            class="flex items-center justify-between w-full px-3 py-2 border-none bg-transparent text-foreground cursor-pointer rounded text-[13px] text-left"
            :class="{ 'bg-accent/10': i === selectedIndex }"
            @click="execute(cmd)"
            @mouseenter="selectedIndex = i"
          >
            <span>{{ cmd.label }}</span>
            <span class="font-mono text-[11px] text-muted-foreground" v-if="cmd.shortcut">{{ cmd.shortcut }}</span>
          </button>
        </div>
        <div v-else class="p-4 text-center text-muted-foreground text-[13px]">無匹配命令</div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'

const props = defineProps({
  visible: Boolean,
})
const emit = defineEmits(['close', 'execute'])

const query = ref('')
const selectedIndex = ref(0)
const inputRef = ref(null)

const commands = [
  { id: 'save', label: '保存文件', shortcut: 'Ctrl+S', action: 'save' },
  { id: 'focus', label: '切換專注模式', shortcut: 'Ctrl+\\', action: 'focusMode' },
  { id: 'history', label: '切換歷史面板', shortcut: 'Ctrl+Shift+H', action: 'history' },
  { id: 'sidebar', label: '切換側邊欄', action: 'sidebar' },
  { id: 'sync-graph', label: '同步到圖譜', action: 'syncGraph' },
  { id: 'bold', label: '粗體', shortcut: 'Ctrl+B', action: 'bold' },
  { id: 'italic', label: '斜體', shortcut: 'Ctrl+I', action: 'italic' },
  { id: 'wikilink', label: '插入 Wikilink', shortcut: 'Ctrl+K', action: 'wikilink' },
  { id: 'refresh', label: '刷新圖譜', action: 'refreshGraph' },
  { id: 'rescan', label: '重新掃描章節', action: 'rescan' },
  { id: 'immersive', label: '沉浸式寫作模式', action: 'immersive' },
  { id: 'style-check', label: '風格檢查', action: 'styleCheck' },
  { id: 'causal-trace', label: '因果追蹤', action: 'causalTrace' },
]

const filtered = computed(() => {
  if (!query.value) return commands
  const q = query.value.toLowerCase()
  return commands.filter(c => c.label.toLowerCase().includes(q) || c.id.includes(q))
})

watch(() => props.visible, (v) => {
  if (v) {
    query.value = ''
    selectedIndex.value = 0
    nextTick(() => inputRef.value?.focus())
  }
})

watch(filtered, () => { selectedIndex.value = 0 })

function selectNext() {
  if (selectedIndex.value < filtered.value.length - 1) selectedIndex.value++
}
function selectPrev() {
  if (selectedIndex.value > 0) selectedIndex.value--
}
function executeSelected() {
  if (filtered.value[selectedIndex.value]) execute(filtered.value[selectedIndex.value])
}
function execute(cmd) {
  emit('execute', cmd.action)
  emit('close')
}
</script>
