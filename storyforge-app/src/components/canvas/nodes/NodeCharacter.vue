<template>
  <div
    class="backdrop-blur-[12px] border border-border rounded-md p-3.5 w-[260px] shadow-sm transition-all duration-200 text-foreground font-inherit hover:shadow-[var(--shadow-glass)] hover:border-[var(--border-glow)]"
    :class="{ '!border-accent !shadow-[var(--accent-glow)]': selected }"
    :style="{ background: 'var(--color-surface-glass)' }"
  >
    <Handle type="target" position="left" style="background: var(--color-accent); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />

    <div class="flex justify-between items-center border-b border-white/10 pb-2 mb-2">
      <span class="font-display text-base font-bold text-accent">{{ data.name }}</span>
      <span v-if="data.status" class="text-[10px] px-1.5 py-0.5 rounded-full" :class="statusBadgeClass">{{ data.status }}</span>
    </div>

    <div class="text-xs leading-relaxed text-secondary-foreground">
      <p class="mb-2"><strong>動機:</strong> {{ data.motive || '未知' }}</p>
      <div v-if="data.traits && data.traits.length" class="flex flex-wrap gap-1.5">
        <span v-for="t in data.traits.slice(0, 3)" :key="t" class="bg-white/5 border border-[var(--border-light)] px-1.5 py-0.5 rounded-sm text-[10px] text-muted-foreground">{{ t }}</span>
        <span v-if="data.traits.length > 3" class="bg-white/5 border border-[var(--border-light)] px-1.5 py-0.5 rounded-sm text-[10px] text-muted-foreground">...</span>
      </div>
    </div>

    <Handle type="source" position="right" style="background: var(--color-accent); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />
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

const statusBadgeClass = computed(() => {
  const st = props.data.status || '正常'
  if (st.includes('危機') || st.includes('受傷') || st.includes('死亡')) return 'bg-red-500/15 text-[var(--color-error)]'
  if (st.includes('振奮') || st.includes('突破')) return 'bg-green-500/15 text-[var(--color-success)]'
  return 'bg-white/10 text-muted-foreground'
})
</script>
