<template>
  <div
    class="backdrop-blur-[12px] border border-yellow-500/30 rounded-md p-3.5 w-60 shadow-sm transition-all duration-200 text-foreground font-inherit hover:shadow-[0_0_15px_rgba(234,179,8,0.2)] hover:border-yellow-500/60"
    :class="{ '!border-warning !shadow-[0_0_20px_rgba(234,179,8,0.4)]': selected }"
    :style="{ background: 'rgba(40, 30, 20, 0.4)' }"
  >
    <Handle type="target" position="top" style="background: var(--color-warning); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />

    <div class="flex justify-between items-center border-b border-white/10 pb-2 mb-2">
      <span class="font-display text-sm font-bold text-warning flex items-center gap-1.5">
        <span>⚖️</span>
        {{ data.name }}
      </span>
      <span class="text-[10px] px-1.5 py-0.5 rounded-full bg-yellow-500/15 text-warning">{{ data.category || '通用法則' }}</span>
    </div>

    <div class="text-xs leading-relaxed text-secondary-foreground italic">
      <p>"{{ data.content }}"</p>
    </div>

    <Handle type="source" position="bottom" style="background: var(--color-warning); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />
  </div>
</template>

<script setup>
import { Handle } from '@vue-flow/core'

defineProps({
  data: {
    type: Object,
    required: true,
  },
  selected: {
    type: Boolean,
    default: false
  }
})
</script>
