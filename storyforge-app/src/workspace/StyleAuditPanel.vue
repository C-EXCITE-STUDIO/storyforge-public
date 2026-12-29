<template>
  <div class="p-4 overflow-y-auto">
    <div class="flex justify-between items-center mb-4">
      <h3 class="text-[15px] font-semibold">風格審計</h3>
      <div class="flex gap-2 items-center">
        <select v-model="language" class="px-2 py-1 border border-border rounded-md text-xs bg-surface text-foreground">
          <option value="zh-TW">繁體中文</option>
          <option value="zh-CN">简体中文</option>
          <option value="ja">日本語</option>
          <option value="en">English</option>
        </select>
        <Button size="sm" @click="runCheck" :disabled="checking || !text">
          {{ checking ? '檢查中...' : '風格檢查' }}
        </Button>
      </div>
    </div>

    <!-- Score -->
    <div v-if="report" class="flex items-center gap-3 mb-4 p-3 bg-surface rounded-md border border-border">
      <div
        class="w-12 h-12 rounded-full flex items-center justify-center font-mono text-lg font-bold"
        :class="report.passes ? 'bg-[rgba(46,184,92,0.12)] text-success' : 'bg-[rgba(229,62,62,0.12)] text-[#e53e3e]'"
      >
        {{ Math.round(report.score * 100) }}
      </div>
      <span class="text-sm font-medium text-secondary-foreground">{{ report.passes ? '通過' : '未通過' }}</span>
    </div>

    <!-- Issues list -->
    <div v-if="report?.issues?.length">
      <h4 class="text-[13px] font-semibold text-secondary-foreground mb-2">違規項 ({{ report.issues.length }})</h4>
      <div v-for="(issue, i) in report.issues" :key="i" class="p-[10px] bg-surface border border-border border-l-[3px] border-l-[#e53e3e] rounded-md mb-[6px] relative">
        <div class="flex justify-between text-xs font-mono mb-1">
          <span class="font-semibold text-[#e53e3e]">{{ issue.rule }}</span>
          <span class="text-muted-foreground">{{ issue.location }}</span>
        </div>
        <p class="text-[13px] text-secondary-foreground leading-relaxed">{{ issue.description }}</p>
        <button class="absolute top-2 right-2 bg-transparent border-none text-[11px] text-muted-foreground cursor-pointer hover:text-foreground" @click="dismissIssue(i)">忽略</button>
      </div>
    </div>

    <!-- Polish section -->
    <div v-if="report && !report.passes" class="mt-4 pt-3 border-t border-border">
      <Button size="sm" @click="runPolish" :disabled="polishing">
        {{ polishing ? '潤色中...' : 'LLM 風格潤色' }}
      </Button>
    </div>

    <!-- Diff view -->
    <div v-if="polishResult?.changed" class="mt-4">
      <h4 class="text-[13px] font-semibold mb-2">潤色結果</h4>
      <div class="flex gap-2 text-[11px] text-muted-foreground font-mono mb-1">
        <span class="flex-1 text-center">原始</span>
        <span class="flex-1 text-center">潤色後</span>
      </div>
      <div class="flex gap-2">
        <pre class="flex-1 p-[10px] text-xs leading-relaxed rounded-md border border-[rgba(229,62,62,0.2)] bg-[rgba(229,62,62,0.04)] whitespace-pre-wrap break-words max-h-[300px] overflow-y-auto font-[var(--font-serif)]">{{ polishResult.original }}</pre>
        <pre class="flex-1 p-[10px] text-xs leading-relaxed rounded-md border border-[rgba(46,184,92,0.2)] bg-[rgba(46,184,92,0.04)] whitespace-pre-wrap break-words max-h-[300px] overflow-y-auto font-[var(--font-serif)]">{{ polishResult.polished }}</pre>
      </div>
      <div class="flex gap-2 mt-2 justify-end">
        <Button variant="outline" size="sm" @click="polishResult = null">取消</Button>
        <Button size="sm" @click="acceptPolish">接受潤色</Button>
      </div>
    </div>

    <!-- No issues -->
    <div v-if="report && report.passes && !report.issues.length" class="text-center p-5 text-success text-sm">
      風格檢查全部通過
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { Button } from '@/components/ui/button'

const BASE_URL = (typeof window !== 'undefined' && window.__TAURI__)
  ? 'http://127.0.0.1:5001'
  : (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001')

const props = defineProps({
  text: { type: String, default: '' },
})

const emit = defineEmits(['accept-polish'])

const language = ref('zh-TW')
const checking = ref(false)
const polishing = ref(false)
const report = ref(null)
const polishResult = ref(null)

async function runCheck() {
  if (!props.text) return
  checking.value = true
  polishResult.value = null

  try {
    const res = await fetch(`${BASE_URL}/api/style/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: props.text, language: language.value }),
    })
    const json = await res.json()
    if (json.success) {
      report.value = json.data
    }
  } catch (e) {
    console.error('[StyleAudit] 檢查失敗:', e)
  } finally {
    checking.value = false
  }
}

async function runPolish() {
  if (!props.text) return
  polishing.value = true

  try {
    const res = await fetch(`${BASE_URL}/api/style/polish`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: props.text, language: language.value }),
    })
    const json = await res.json()
    if (json.success) {
      polishResult.value = json.data
    }
  } catch (e) {
    console.error('[StyleAudit] 潤色失敗:', e)
  } finally {
    polishing.value = false
  }
}

function dismissIssue(index) {
  if (report.value?.issues) {
    report.value.issues.splice(index, 1)
  }
}

function acceptPolish() {
  if (polishResult.value?.polished) {
    emit('accept-polish', polishResult.value.polished)
    polishResult.value = null
  }
}
</script>
