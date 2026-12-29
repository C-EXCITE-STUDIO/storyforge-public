<template>
  <div
    class="backdrop-blur-[12px] border border-border rounded-md p-3.5 w-60 shadow-sm transition-all duration-200 text-foreground font-inherit hover:shadow-[var(--shadow-glass)] hover:border-[var(--border-glow)]"
    :class="{ '!border-accent !shadow-[var(--accent-glow)]': selected }"
    :style="{ background: 'var(--color-surface-glass)' }"
  >
    <Handle type="target" position="left" style="background: var(--color-muted-foreground); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />

    <div class="flex justify-between items-center border-b border-white/10 pb-2 mb-2">
      <span class="font-display text-sm font-bold text-foreground">{{ data.name }}</span>
      <span v-if="data.entityType" class="text-[10px] px-1.5 py-0.5 rounded-full bg-white/10 text-muted-foreground">{{ data.entityType }}</span>
    </div>

    <div class="text-xs leading-relaxed text-secondary-foreground">
      <p v-if="data.description" class="italic opacity-80 mb-1.5">{{ truncate(data.description, 80) }}</p>
      <div v-if="data.attributes && displayAttrs.length" class="flex flex-col gap-1">
        <span v-for="a in displayAttrs" :key="a.key" class="text-[11px] text-secondary-foreground">
          <span class="text-muted-foreground font-medium">{{ a.key }}:</span> {{ a.value }}
        </span>
      </div>
    </div>

    <Handle type="source" position="right" style="background: var(--color-muted-foreground); width: 10px; height: 10px; border: 2px solid var(--color-surface-glass);" />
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

const displayAttrs = computed(() => {
  const attrs = props.data.attributes
  if (!attrs || typeof attrs !== 'object') return []
  return Object.entries(attrs)
    .filter(([_, v]) => v && String(v).length < 50)
    .slice(0, 3)
    .map(([key, value]) => ({ key, value: String(value) }))
})

function truncate(str, len) {
  if (!str) return ''
  return str.length > len ? str.slice(0, len) + '...' : str
}
</script>
