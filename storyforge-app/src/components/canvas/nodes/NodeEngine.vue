<template>
  <div
    class="backdrop-blur-[16px] rounded-xl p-4 w-[280px] transition-all duration-200 text-foreground font-inherit hover:shadow-[0_8px_30px_rgba(56,189,248,0.15)] hover:border-sky-400/60"
    :class="{
      '!border-[var(--color-info)] !shadow-[0_0_25px_rgba(56,189,248,0.4)]': selected
    }"
    :style="{
      background: 'rgba(15, 30, 45, 0.6)',
      border: selected ? undefined : '1px solid rgba(56, 189, 248, 0.3)',
      boxShadow: selected ? undefined : '0 4px 20px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.1)'
    }"
  >
    <!-- Multiple Inputs for characters and settings -->
    <Handle type="target" position="left" style="background: var(--color-info); width: 12px; height: 12px; border-radius: 4px; border: 2px solid var(--color-surface-glass);" />

    <div class="flex justify-between items-center border-b border-white/10 pb-2.5 mb-2.5">
      <span class="font-display text-[15px] font-extrabold text-[var(--color-info)] flex items-center gap-2 tracking-wide">
        <span>⚙️</span>
        {{ data.name || '敘事引擎 (Engine)' }}
      </span>
      <span class="text-[10px] font-mono px-1.5 py-0.5 rounded-sm font-bold bg-sky-400/15 text-[var(--color-info)] border border-sky-400/30">{{ data.status || 'IDLE' }}</span>
    </div>

    <div class="text-xs leading-relaxed text-secondary-foreground">
      <p class="mb-4">{{ data.description || '將連接的角色丟入引擎進行推演。' }}</p>

      <div class="flex justify-center">
        <button
          class="bg-gradient-to-br from-[var(--color-info)] to-[#0284c7] border-none rounded-md px-4 py-2 text-white font-bold font-mono text-xs cursor-pointer transition-all duration-200 w-full hover:-translate-y-px hover:shadow-[0_4px_12px_rgba(56,189,248,0.4)] active:translate-y-px"
          @click="data.onRun && data.onRun(data.id)"
        >
          ▶ 執行推演 (Run)
        </button>
      </div>
    </div>

    <!-- Output: The generated event -->
    <Handle type="source" position="right" style="background: var(--color-success); width: 12px; height: 12px; border-radius: 4px; border: 2px solid var(--color-surface-glass);" />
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
