<template>
  <div class="max-w-[1100px]">
    <div class="flex justify-between items-center mb-5">
      <h2 class="font-display text-[28px]">版本歷史</h2>
      <div class="flex items-center gap-3">
        <span class="font-mono text-xs text-muted-foreground">{{ entries.length }} commits</span>
        <Badge v-if="mode" :variant="mode === 'git' ? 'accent' : 'muted'">{{ mode }}</Badge>
        <Button v-if="!initialized" size="sm" @click="initGit" :disabled="initializing">
          {{ initializing ? '初始化中...' : '初始化版本控制' }}
        </Button>
        <Button variant="outline" size="sm" @click="commitManual" :disabled="committing">
          手動提交
        </Button>
      </div>
    </div>

    <!-- Init state -->
    <Card v-if="!initialized && !loading" class="text-center py-12 px-6">
      <FileText :size="32" class="mb-3 text-muted-foreground" />
      <p class="text-secondary-foreground text-sm mb-2">尚未初始化版本控制</p>
      <p class="text-muted-foreground text-xs">點擊上方按鈕初始化 Git 倉庫（或快照模式）</p>
    </Card>

    <!-- Loading -->
    <Card v-else-if="loading" class="text-center py-[60px]">
      <p class="font-mono text-[13px] text-muted-foreground">載入版本歷史...</p>
    </Card>

    <!-- Empty -->
    <Card v-else-if="!entries.length" class="text-center py-12 px-6">
      <FileText :size="32" class="mb-3 text-muted-foreground" />
      <p class="text-muted-foreground text-[13px]">暫無提交記錄。編輯 Vault 文件後系統會自動提交。</p>
    </Card>

    <!-- Main layout -->
    <div v-else class="grid grid-cols-2 gap-5">
      <!-- Left: Commit timeline -->
      <div>
        <div v-for="(entry, i) in entries" :key="entry.hash" class="flex gap-4">
          <div class="flex flex-col items-center w-6 shrink-0">
            <div class="w-2.5 h-2.5 rounded-full shrink-0"
              :class="i === 0 ? 'bg-accent shadow-[0_0_0_3px_rgba(201,169,89,0.2)]' : 'bg-border-dark'"></div>
            <div v-if="i < entries.length - 1" class="w-0.5 flex-1 bg-border my-1"></div>
          </div>
          <Card
            class="mb-3 cursor-pointer"
            :class="selectedHash === entry.hash ? 'border-accent bg-[rgba(201,169,89,0.03)]' : ''"
            @click="selectEntry(entry)"
          >
            <div class="flex justify-between items-center mb-1.5">
              <div class="flex items-center gap-2">
                <span class="font-mono text-[13px] font-semibold text-accent">{{ entry.short_hash }}</span>
                <Badge v-if="i === 0" variant="accent">latest</Badge>
                <Badge v-if="entry.author && entry.author !== 'local'" variant="muted">{{ entry.author }}</Badge>
              </div>
              <span class="text-[11px] text-muted-foreground font-mono">{{ formatTime(entry.time) }}</span>
            </div>
            <p class="text-[13px] text-secondary-foreground m-0">{{ entry.message }}</p>
          </Card>
        </div>
      </div>

      <!-- Right: Diff view -->
      <div>
        <Card v-if="selectedHash" class="sticky top-5">
          <div class="flex justify-between items-center mb-3">
            <div>
              <span class="font-mono text-sm font-semibold text-accent">{{ selectedHash.slice(0, 7) }}</span>
              <span class="text-xs text-secondary-foreground ml-2">{{ selectedEntry?.message }}</span>
            </div>
          </div>
          <DiffView :diff-text="diffText" />
        </Card>
        <Card v-else class="text-center py-10 px-5 sticky top-5">
          <FileText :size="24" class="text-muted-foreground mb-2" />
          <p class="text-[13px] text-muted-foreground">點擊提交查看差異</p>
        </Card>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { isTauri } from '@/api/vaultLocal.js'
import { gitInit, gitLog, gitDiff, gitCommit, gitStatus } from '@/api/gitLocal.js'
import DiffView from '@/components/git/DiffView.vue'
import { FileText } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const loading = ref(false)
const initializing = ref(false)
const committing = ref(false)
const initialized = ref(false)
const mode = ref('')
const entries = ref([])
const selectedHash = ref('')
const diffText = ref('')

const selectedEntry = computed(() => entries.value.find(e => e.hash === selectedHash.value))

function formatTime(ts) {
  if (!ts) return ''
  try {
    const d = new Date(ts)
    if (isNaN(d.getTime())) return ts
    return d.toLocaleDateString('zh-TW') + ' ' + d.toLocaleTimeString('zh-TW', { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ts
  }
}

async function initGit() {
  initializing.value = true
  try {
    const result = await gitInit()
    initialized.value = result.initialized
    mode.value = result.mode
    await loadLog()
  } catch (err) {
    console.error('[Versions] Init failed:', err)
  } finally {
    initializing.value = false
  }
}

async function loadLog() {
  loading.value = true
  try {
    entries.value = await gitLog(50)
    initialized.value = true
  } catch (err) {
    console.error('[Versions] Load log failed:', err)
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
    diffText.value = '差異載入失敗: ' + err
  }
}

async function commitManual() {
  const message = prompt('提交訊息：')
  if (!message) return
  committing.value = true
  try {
    await gitCommit(message)
    await loadLog()
  } catch (err) {
    console.error('[Versions] Commit failed:', err)
  } finally {
    committing.value = false
  }
}

onMounted(async () => {
  if (!isTauri()) return
  // Try loading log directly — if vault is already git-initialized this works
  try {
    await loadLog()
  } catch {
    // Not initialized yet
    initialized.value = false
  }
})
</script>
