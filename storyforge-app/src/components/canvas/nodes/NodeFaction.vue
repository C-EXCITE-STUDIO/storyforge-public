<template>
  <div
    class="backdrop-blur-[12px] rounded-md p-3.5 w-[280px] shadow-sm transition-all duration-200 text-foreground font-inherit"
    :class="{
      'border border-red-400/40 hover:shadow-[0_0_15px_rgba(165,91,91,0.25)] hover:border-red-400/70': !selected,
      '!border-[var(--faction-color,_#A55B5B)] !shadow-[0_0_20px_rgba(165,91,91,0.4)]': selected
    }"
    :style="{ background: 'rgba(120, 40, 40, 0.35)' }"
  >
    <Handle type="target" position="left" style="background: var(--faction-color, #A55B5B); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />

    <div class="flex justify-between items-center border-b border-white/10 pb-2 mb-2">
      <span class="font-display text-[15px] font-bold text-[#D4837A] flex items-center gap-1.5">
        <span>⚔</span>
        {{ data.name }}
      </span>
      <span class="text-[10px] px-1.5 py-0.5 rounded-full" :class="statusBadgeClass">{{ data.faction_status || '活躍' }}</span>
    </div>

    <div class="text-xs leading-relaxed text-secondary-foreground">
      <p v-if="data.ideology" class="mb-2 italic opacity-85">{{ truncate(data.ideology, 60) }}</p>
      <div class="flex gap-2.5 flex-wrap">
        <span v-if="memberCount" class="bg-[rgba(165,91,91,0.15)] px-2 py-0.5 rounded-full text-[10px] text-secondary-foreground">👥 {{ memberCount }}</span>
        <span v-if="data.structure" class="bg-[rgba(165,91,91,0.15)] px-2 py-0.5 rounded-full text-[10px] text-secondary-foreground">🏗 {{ structureLabel }}</span>
        <span v-if="data.tech_level" class="bg-[rgba(165,91,91,0.15)] px-2 py-0.5 rounded-full text-[10px] text-secondary-foreground">🔬 {{ data.tech_level }}</span>
      </div>
    </div>

    <Handle type="source" position="right" style="background: var(--faction-color, #A55B5B); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />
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

const memberCount = computed(() => {
  const m = props.data.members
  return Array.isArray(m) ? m.length : 0
})

const structureLabel = computed(() => {
  const map = {
    hierarchical: '層級制',
    decentralized: '去中心',
    cellular: '細胞制',
    meritocratic: '精英制'
  }
  return map[props.data.structure] || props.data.structure || ''
})

const statusBadgeClass = computed(() => {
  const s = props.data.faction_status
  if (s === 'dissolved') return 'bg-red-500/15 text-[var(--color-error)]'
  if (s === 'underground') return 'bg-yellow-500/15 text-[var(--color-warning)]'
  if (s === 'active') return 'bg-green-500/15 text-[var(--color-success)]'
  return 'bg-white/10 text-muted-foreground'
})

function truncate(str, len) {
  if (!str) return ''
  return str.length > len ? str.slice(0, len) + '...' : str
}
</script>
