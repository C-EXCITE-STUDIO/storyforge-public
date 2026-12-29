<template>
  <div
    class="backdrop-blur-[12px] border border-border rounded-md p-3 w-[200px] shadow-sm transition-all duration-200"
    :class="{ 'border-accent shadow-[var(--accent-glow)]': selected }"
    :style="{ background: 'var(--color-surface-glass)' }"
  >
    <!-- Top Input Handle (for events) -->
    <Handle type="target" position="top" class="!w-2.5 !h-2.5 bg-surface-alt border-2 border-[var(--color-border-dark)] hover:!bg-accent hover:!border-accent" />

    <div class="flex items-center gap-2.5 mb-2 pb-2 border-b border-border">
      <div class="w-8 h-8 rounded-full bg-surface-alt text-accent flex items-center justify-center font-bold font-mono border border-border">
        {{ data.name ? data.name.charAt(0) : '?' }}
      </div>
      <div class="flex flex-col">
        <div class="text-sm font-semibold text-foreground">{{ data.name }}</div>
        <div class="text-[11px] text-muted-foreground">{{ data.role || 'Role' }}</div>
      </div>
    </div>

    <div class="flex flex-wrap gap-1">
      <div
        class="text-[10px] px-1.5 py-0.5 bg-[rgba(201,169,89,0.1)] text-accent rounded-sm"
        v-for="trait in (data.traits || []).slice(0, 3)"
        :key="trait"
      >
        {{ trait }}
      </div>
    </div>

    <!-- Bottom Output Handle (for relationships/events) -->
    <Handle type="source" position="bottom" class="!w-2.5 !h-2.5 bg-surface-alt border-2 border-[var(--color-border-dark)] hover:!bg-accent hover:!border-accent" />
  </div>
</template>

<script setup>
import { Handle } from '@vue-flow/core';

defineProps({
  data: {
    type: Object,
    required: true,
  },
  selected: {
    type: Boolean,
    default: false,
  }
});
</script>
