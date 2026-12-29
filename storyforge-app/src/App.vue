<script setup>
import ToastList from './components/ToastList.vue'
</script>

<template>
  <router-view />
  <ToastList />
</template>

<style>
/* Typography — matched to DESIGN.md */
@import url('https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

/* Scrollbar */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: var(--color-muted); }
::-webkit-scrollbar-thumb { background: var(--color-border-dark); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--color-text-muted); }

::selection { background: oklch(0.68 0.12 80 / 0.25); color: var(--color-foreground); }
</style>
