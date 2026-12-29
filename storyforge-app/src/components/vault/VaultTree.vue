<template>
  <div class="flex flex-col h-full text-[13px]">
    <div class="flex items-center justify-between px-3 py-2 border-b border-border">
      <span class="font-semibold text-foreground text-xs uppercase tracking-widest">Vault</span>
      <button
        class="bg-transparent border-none cursor-pointer text-muted-foreground p-0.5 flex items-center hover:text-accent"
        @click="$emit('refresh')"
        title="重新整理"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 2v6h-6"/><path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M3 22v-6h6"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/></svg>
      </button>
    </div>
    <div class="flex-1 overflow-y-auto py-1">
      <VaultTreeNode
        v-for="node in tree"
        :key="node.path"
        :node="node"
        :selected-path="selectedPath"
        :depth="0"
        @select="$emit('select', $event)"
        @create="$emit('create', $event)"
        @rename="$emit('rename', $event)"
        @delete="$emit('delete', $event)"
      />
      <div v-if="!tree.length" class="px-3 py-4 text-muted-foreground text-xs text-center">尚無文件</div>
    </div>
  </div>
</template>

<script setup>
import VaultTreeNode from './VaultTreeNode.vue'

defineProps({
  tree: { type: Array, default: () => [] },
  selectedPath: { type: String, default: '' },
})

defineEmits(['select', 'refresh', 'create', 'rename', 'delete'])
</script>
