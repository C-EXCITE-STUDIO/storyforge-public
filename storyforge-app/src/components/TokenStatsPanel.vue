<template>
  <div class="w-[320px] min-w-[280px] border-l border-border bg-surface flex flex-col overflow-y-auto">
    <div class="flex items-center justify-between px-3 py-2 border-b border-border text-[13px] font-semibold">
      <span>Token 統計</span>
      <button class="bg-transparent border-none cursor-pointer text-muted-foreground text-sm px-1.5 py-0.5 hover:text-foreground" @click="$emit('close')">✕</button>
    </div>

    <div v-if="loading" class="text-center p-6 text-muted-foreground text-xs">載入中...</div>

    <div v-else-if="error" class="text-center p-6 text-error text-xs">{{ error }}</div>

    <div v-else-if="stats" class="p-3">
      <!-- Summary cards -->
      <div class="grid grid-cols-2 gap-2 mb-4">
        <div class="p-2.5 bg-surface-alt rounded-md text-center">
          <div class="text-base font-bold text-foreground font-mono">{{ formatNumber(stats.total_calls) }}</div>
          <div class="text-[10px] text-muted-foreground mt-0.5">總調用</div>
        </div>
        <div class="p-2.5 bg-surface-alt rounded-md text-center">
          <div class="text-base font-bold text-foreground font-mono">{{ formatTokens(stats.total_tokens) }}</div>
          <div class="text-[10px] text-muted-foreground mt-0.5">總 Token</div>
        </div>
        <div class="p-2.5 bg-surface-alt rounded-md text-center">
          <div class="text-base font-bold text-foreground font-mono">${{ stats.total_cost.toFixed(2) }}</div>
          <div class="text-[10px] text-muted-foreground mt-0.5">總成本</div>
        </div>
        <div class="p-2.5 bg-surface-alt rounded-md text-center">
          <div class="text-base font-bold text-foreground font-mono">{{ Math.round(stats.avg_latency_ms) }}ms</div>
          <div class="text-[10px] text-muted-foreground mt-0.5">平均延遲</div>
        </div>
      </div>

      <!-- By feature bar chart -->
      <div v-if="featureEntries.length" class="mb-4">
        <div class="text-[11px] font-semibold text-secondary-foreground mb-2 uppercase tracking-wider">按功能分類</div>
        <div class="flex flex-col gap-1.5">
          <div v-for="f in featureEntries" :key="f.name" class="flex items-center gap-2">
            <div class="w-20 text-[11px] text-secondary-foreground whitespace-nowrap overflow-hidden text-ellipsis flex-shrink-0">{{ f.name }}</div>
            <div class="flex-1 h-3 bg-surface-alt rounded-sm overflow-hidden">
              <div class="h-full rounded-sm transition-[width] duration-300" :style="{ width: f.pct + '%', background: barColor(f.idx) }"></div>
            </div>
            <div class="w-[50px] text-[10px] text-muted-foreground text-right font-mono flex-shrink-0">{{ f.calls }} 次</div>
          </div>
        </div>
      </div>

      <!-- By date trend -->
      <div v-if="stats.by_date && stats.by_date.length" class="mb-4">
        <div class="text-[11px] font-semibold text-secondary-foreground mb-2 uppercase tracking-wider">最近 7 天</div>
        <div class="flex items-end gap-1 h-20 py-1">
          <div v-for="d in stats.by_date" :key="d.date" class="flex-1 flex flex-col items-center h-full">
            <div class="flex-1 w-full flex items-end justify-center">
              <div class="w-[60%] bg-accent rounded-t-sm transition-[height] duration-300 min-h-[2px]" :style="{ height: datePct(d.calls) + '%' }"></div>
            </div>
            <div class="text-[9px] text-muted-foreground mt-0.5">{{ d.date.slice(5) }}</div>
            <div class="text-[9px] text-muted-foreground font-mono">{{ d.calls }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

const props = defineProps({
  projectId: { type: String, default: '' }
})

defineEmits(['close'])

const loading = ref(false)
const error = ref('')
const stats = ref(null)

const COLORS = ['#C9A959', '#59A9C9', '#22c55e', '#9382BA', '#ef4444', '#f97316']

const featureEntries = computed(() => {
  if (!stats.value?.by_feature) return []
  const entries = Object.entries(stats.value.by_feature)
    .map(([name, data], idx) => ({
      name,
      calls: data.calls,
      tokens: data.tokens,
      cost: data.cost,
      idx,
    }))
    .sort((a, b) => b.calls - a.calls)
  const max = Math.max(...entries.map(e => e.calls), 1)
  return entries.map(e => ({ ...e, pct: (e.calls / max) * 100 }))
})

function datePct(calls) {
  if (!stats.value?.by_date) return 0
  const max = Math.max(...stats.value.by_date.map(d => d.calls), 1)
  return (calls / max) * 100
}

function barColor(idx) {
  return COLORS[idx % COLORS.length]
}

function formatNumber(n) {
  if (n >= 1000) return (n / 1000).toFixed(1) + 'k'
  return String(n)
}

function formatTokens(n) {
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M'
  if (n >= 1000) return (n / 1000).toFixed(1) + 'k'
  return String(n)
}

async function loadStats() {
  loading.value = true
  error.value = ''
  try {
    const base = 'http://127.0.0.1:5001'
    const url = props.projectId
      ? `${base}/api/task/llm-logs-stats?project_id=${props.projectId}`
      : `${base}/api/task/llm-logs-stats`
    const res = await fetch(url)
    const data = await res.json()
    if (data.success) {
      stats.value = data.data
    } else {
      error.value = data.error || '載入失敗'
    }
  } catch (e) {
    error.value = '無法連接後端'
  } finally {
    loading.value = false
  }
}

onMounted(loadStats)
</script>
