<template>
  <div
    class="backdrop-blur-[12px] rounded-md p-3.5 w-[260px] shadow-sm transition-all duration-200 text-foreground font-inherit"
    :class="[
      statusClass === 'status-planned' ? 'border-dashed border-[rgba(74,124,89,0.4)]' : 'border border-[rgba(74,124,89,0.4)]',
      statusClass === 'status-prevented' ? 'opacity-55' : '',
      selected ? '!border-[#4A7C59] !shadow-[0_0_20px_rgba(74,124,89,0.4)]' : 'hover:shadow-[0_0_15px_rgba(74,124,89,0.25)] hover:border-[rgba(74,124,89,0.7)]'
    ]"
    :style="{ background: 'rgba(40, 80, 40, 0.3)' }"
  >
    <Handle type="target" position="top" style="background: #4A7C59; width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />

    <div class="flex justify-between items-center border-b border-white/10 pb-2 mb-2">
      <span class="font-display text-sm font-bold text-[#6BA87A] flex items-center gap-1.5">
        <span>◈</span>
        {{ data.title }}
      </span>
      <span class="text-[10px] px-1.5 py-0.5 rounded-full" :class="eventBadgeClass">{{ statusLabel }}</span>
    </div>

    <div class="text-xs leading-relaxed text-secondary-foreground">
      <p v-if="data.event_time" class="font-mono text-[11px] text-muted-foreground mb-1.5">⏱ {{ formatTime(data.event_time) }}</p>
      <p v-if="data.description" class="italic opacity-85 mb-1.5">{{ truncate(data.description, 80) }}</p>
      <div class="flex gap-2">
        <span v-if="participantCount" class="bg-[rgba(74,124,89,0.15)] px-2 py-0.5 rounded-full text-[10px] text-secondary-foreground">👤 {{ participantCount }}</span>
        <span v-if="data.world_line_id && data.world_line_id !== 'main'" class="bg-[rgba(74,124,89,0.15)] px-2 py-0.5 rounded-full text-[10px] text-secondary-foreground">🔄 {{ data.world_line_id }}</span>
      </div>
    </div>

    <Handle type="source" position="bottom" style="background: #4A7C59; width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Handle } from '@vue-flow/core'

const props = defineProps({
  data: {
    type: Object,
    required: true,
  },
  selected: {
    type: Boolean,
    default: false
  }
})

const participantCount = computed(() => {
  const p = props.data.participants
  return Array.isArray(p) ? p.length : 0
})

const statusLabel = computed(() => {
  const map = {
    happened: '已發生',
    planned: '計劃中',
    prevented: '已阻止',
    retconned: '已改寫'
  }
  return map[props.data.status] || props.data.status || '未知'
})

const eventBadgeClass = computed(() => {
  const s = props.data.status
  if (s === 'happened') return 'bg-green-500/15 text-[var(--color-success)]'
  if (s === 'planned') return 'bg-yellow-500/15 text-[var(--color-warning)]'
  if (s === 'prevented' || s === 'retconned') return 'bg-white/10 text-muted-foreground'
  return 'bg-white/10 text-muted-foreground'
})

const statusClass = computed(() => {
  const s = props.data.status
  if (s === 'planned') return 'status-planned'
  if (s === 'prevented') return 'status-prevented'
  return ''
})

function formatTime(t) {
  if (!t) return ''
  try {
    const d = new Date(t)
    if (isNaN(d.getTime())) return t
    return d.toLocaleDateString('zh-TW', { year: 'numeric', month: 'short', day: 'numeric' })
  } catch {
    return t
  }
}

function truncate(str, len) {
  if (!str) return ''
  return str.length > len ? str.slice(0, len) + '...' : str
}
</script>
