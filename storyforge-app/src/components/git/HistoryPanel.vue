<template>
  <div class="w-[300px] min-w-[260px] border-l border-border bg-surface flex flex-col overflow-hidden">
    <div class="flex items-center justify-between px-3 py-2 border-b border-border text-[13px] font-semibold">
      <span>提交歷史</span>
      <button class="bg-transparent border-none cursor-pointer text-muted-foreground text-sm px-1.5 py-0.5 hover:text-foreground" @click="$emit('close')" title="關閉">✕</button>
    </div>

    <div v-if="loading" class="text-center p-6 text-muted-foreground text-xs">載入中...</div>

    <div v-else-if="!entries.length" class="text-center p-6 text-muted-foreground text-xs">
      暫無提交記錄
    </div>

    <div v-else class="flex-1 overflow-y-auto py-1">
      <div
        v-for="entry in entries"
        :key="entry.hash"
        class="flex gap-2 px-3 py-1.5 cursor-pointer transition-colors duration-150"
        :class="selectedHash === entry.hash ? 'bg-accent/10' : 'hover:bg-accent/5'"
        @click="selectEntry(entry)"
      >
        <div class="flex flex-col items-center pt-1.5">
          <div
            class="w-2 h-2 rounded-full shrink-0"
            :class="selectedHash === entry.hash ? 'bg-accent shadow-[0_0_0_2px_rgba(201,169,89,0.2)]' : 'bg-border-dark'"
          ></div>
        </div>
        <div class="flex-1 min-w-0">
          <div class="text-xs text-foreground whitespace-nowrap overflow-hidden text-ellipsis">{{ entry.message }}</div>
          <div class="flex gap-2 text-[10px] text-muted-foreground mt-0.5 font-mono">
            <span class="text-accent">{{ entry.short_hash }}</span>
            <span>{{ formatTime(entry.time) }}</span>
            <span v-if="entry.author !== 'local'">{{ entry.author }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Diff section -->
    <div v-if="selectedHash && diffText" class="border-t border-border max-h-[300px] overflow-y-auto">
      <div class="flex items-center justify-between px-3 py-1.5 text-[11px] font-semibold text-muted-foreground border-b border-border/50">
        <span>差異: {{ selectedHash.slice(0, 7) }}</span>
        <button
          v-if="currentFilePath"
          class="text-[10px] px-2 py-0.5 border border-error text-error bg-transparent rounded cursor-pointer hover:bg-error/8"
          @click="rollbackFile"
          title="回滾此文件到該版本"
        >
          回滾此文件
        </button>
      </div>
      <DiffView :diff-text="diffText" />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { gitLog, gitDiff, gitCheckoutFile } from '@/api/gitLocal.js'
import DiffView from './DiffView.vue'

const props = defineProps({
  currentFilePath: { type: String, default: '' }
})

const emit = defineEmits(['close', 'rollback'])

const loading = ref(false)
const entries = ref([])
const selectedHash = ref('')
const diffText = ref('')

function formatTime(ts) {
  if (!ts) return ''
  try {
    const d = new Date(ts)
    if (isNaN(d.getTime())) return ts
    return d.toLocaleDateString('zh-TW', { month: 'short', day: 'numeric' }) + ' ' +
      d.toLocaleTimeString('zh-TW', { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ts
  }
}

async function loadHistory() {
  loading.value = true
  try {
    entries.value = await gitLog(20)
  } catch (err) {
    console.error('[History] Failed to load log:', err)
  } finally {
    loading.value = false
  }
}

async function selectEntry(entry) {
  if (selectedHash.value === entry.hash) {
    selectedHash.value = ''
    diffText.value = ''
    return
  }
  selectedHash.value = entry.hash
  try {
    diffText.value = await gitDiff(entry.hash)
  } catch (err) {
    console.error('[History] Failed to load diff:', err)
    diffText.value = '差異載入失敗'
  }
}

async function rollbackFile() {
  if (!selectedHash.value || !props.currentFilePath) return
  if (!confirm(`確定將 ${props.currentFilePath} 回滾到 ${selectedHash.value.slice(0, 7)}？`)) return
  try {
    await gitCheckoutFile(selectedHash.value, props.currentFilePath)
    emit('rollback', { hash: selectedHash.value, path: props.currentFilePath })
  } catch (err) {
    console.error('[History] Rollback failed:', err)
    alert('回滾失敗: ' + err)
  }
}

onMounted(loadHistory)
</script>
