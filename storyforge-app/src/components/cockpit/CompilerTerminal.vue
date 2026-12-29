<!-- frontend/src/components/cockpit/CompilerTerminal.vue -->
<template>
  <div class="font-mono text-sm">
    <div v-if="loading" class="mb-2 p-1 border-l-[3px] border-transparent text-[#44ff44]">Compiling...</div>
    <div v-for="(log, idx) in logs" :key="idx" :class="[
      'mb-2 p-1 border-l-[3px] border-transparent',
      (log.type.toLowerCase() === 'error' || log.type.toLowerCase() === 'world_law_violation') ? 'border-[#ff4444] text-[#ff8888]' : '',
      log.type.toLowerCase() === 'character_ooc' ? 'border-[#ffaa00] text-[#ffcc66]' : '',
      log.type.toLowerCase() === 'success' ? 'text-[#44ff44]' : ''
    ]">
      <span class="font-bold">[{{ log.type }}]</span> {{ log.message }}
      <div v-if="log.suggestion" class="text-[#88ccff] mt-1 italic">Suggestion: {{ log.suggestion }}</div>
    </div>
    <div v-if="logs.length === 0 && !loading" class="mb-2 p-1 text-[#44ff44]">
      [SUCCESS] No conflicts detected.
    </div>
  </div>
</template>

<script setup>
defineProps({
  logs: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false }
});
</script>
