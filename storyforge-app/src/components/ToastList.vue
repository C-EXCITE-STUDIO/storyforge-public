<template>
  <div class="fixed top-6 right-6 z-[10000] flex flex-col gap-2.5 pointer-events-none">
    <TransitionGroup name="toast">
      <div
        v-for="t in toasts"
        :key="t.id"
        class="pointer-events-auto min-w-[280px] max-w-[420px] px-4 py-3 rounded-md bg-surface border border-border shadow-lg flex items-center gap-3 cursor-pointer backdrop-blur-[20px]"
        :class="{
          'border-l-4 border-l-success': t.type === 'success',
          'border-l-4 border-l-error': t.type === 'error',
          'border-l-4 border-l-warning': t.type === 'warning',
          'border-l-4 border-l-blue-400': t.type === 'info'
        }"
        @click="removeToast(t.id)"
      >
        <span class="w-6 h-6 rounded-full flex items-center justify-center text-sm font-bold"
          :class="{
            'bg-emerald-400/10 text-success': t.type === 'success',
            'bg-red-400/10 text-error': t.type === 'error',
            'bg-amber-400/10 text-warning': t.type === 'warning',
            'bg-blue-400/10 text-blue-400': t.type === 'info'
          }"
        >
          <template v-if="t.type === 'success'">✓</template>
          <template v-else-if="t.type === 'error'">✕</template>
          <template v-else-if="t.type === 'warning'">⚠</template>
          <template v-else>ℹ</template>
        </span>
        <span class="text-sm text-foreground leading-snug">{{ t.msg }}</span>
      </div>
    </TransitionGroup>
  </div>
</template>

<script setup>
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'

const store = useProjectStore()
const { toasts } = storeToRefs(store)
const { removeToast } = store
</script>

<style scoped>
.toast-enter-active, .toast-leave-active {
  transition: all 0.4s cubic-bezier(0.19, 1, 0.22, 1);
}
.toast-enter-from {
  opacity: 0;
  transform: translateX(40px) scale(0.9);
}
.toast-leave-to {
  opacity: 0;
  transform: translateY(-20px) scale(0.9);
}
</style>
