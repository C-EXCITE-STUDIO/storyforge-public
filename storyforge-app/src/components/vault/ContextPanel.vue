<template>
  <div class="flex flex-col h-full text-xs border-l border-border bg-surface w-[220px] min-w-[180px] overflow-y-auto">
    <div class="flex items-center justify-between px-2.5 py-2 border-b border-border">
      <span class="font-semibold text-foreground text-[11px] uppercase tracking-widest">上下文</span>
      <button
        class="bg-transparent border-none cursor-pointer text-muted-foreground p-0.5 flex hover:text-accent"
        @click="loadContext"
        :disabled="loading"
        title="刷新上下文"
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 2v6h-6"/><path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M3 22v-6h6"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/></svg>
      </button>
    </div>

    <div v-if="loading" class="p-4 text-muted-foreground text-center">載入中...</div>

    <div v-else-if="context" class="py-1.5">
      <!-- Related Entities -->
      <div v-if="context.related_entities?.length" class="px-2.5 mb-2">
        <h4 class="text-[10px] uppercase text-muted-foreground m-0 mb-1 flex items-center gap-1">相關實體 <span class="bg-accent/12 text-accent px-[5px] rounded-lg text-[9px]">{{ context.related_entities.length }}</span></h4>
        <div
          v-for="entity in context.related_entities.slice(0, 8)"
          :key="entity.id"
          class="flex items-center gap-1.5 py-[3px]"
          :class="entity.match === 'exact' && ' [&_span:first-child]:bg-accent/12 [&_span:first-child]:text-accent'"
        >
          <span class="text-[9px] px-[5px] rounded bg-surface-alt text-muted-foreground shrink-0">{{ entity.type }}</span>
          <span class="overflow-hidden text-ellipsis whitespace-nowrap text-foreground">{{ entity.name }}</span>
        </div>
      </div>

      <!-- Connected Entities -->
      <div v-if="context.connected_entities?.length" class="px-2.5 mb-2">
        <h4 class="text-[10px] uppercase text-muted-foreground m-0 mb-1 flex items-center gap-1">關聯實體</h4>
        <div
          v-for="entity in context.connected_entities.slice(0, 6)"
          :key="entity.id"
          class="flex items-center gap-1.5 py-[3px]"
        >
          <span class="text-[9px] text-muted-foreground shrink-0">{{ entity.relationship }}</span>
          <span class="overflow-hidden text-ellipsis whitespace-nowrap text-foreground">{{ entity.name }}</span>
        </div>
      </div>

      <!-- World Laws -->
      <div v-if="context.world_laws?.length" class="px-2.5">
        <h4 class="text-[10px] uppercase text-muted-foreground m-0 mb-1 flex items-center gap-1">世界法則</h4>
        <div v-for="law in context.world_laws" :key="law.name" class="py-[3px]">
          <span class="font-medium text-accent block">{{ law.name }}</span>
          <span class="text-muted-foreground text-[11px] block overflow-hidden text-ellipsis whitespace-nowrap">{{ law.description }}</span>
        </div>
      </div>

      <div v-if="!context.related_entities?.length && !context.connected_entities?.length" class="px-2.5 py-4 text-muted-foreground text-center text-[11px]">
        無相關上下文
      </div>
    </div>

    <div v-else class="px-2.5 py-4 text-muted-foreground text-center text-[11px]">
      <p>打開文件後查看上下文</p>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { getVaultContext } from '@/api/vault.js'

const props = defineProps({
  filePath: { type: String, default: '' },
  projectId: { type: String, default: '' },
})

const context = ref(null)
const loading = ref(false)

watch(() => props.filePath, () => {
  if (props.filePath && props.projectId) {
    loadContext()
  }
}, { immediate: true })

async function loadContext() {
  if (!props.filePath || !props.projectId) return
  loading.value = true
  try {
    const res = await getVaultContext({
      project_id: props.projectId,
      file_path: props.filePath,
    })
    context.value = res.data || res
  } catch (err) {
    console.error('[Context] Failed to load:', err)
    context.value = null
  } finally {
    loading.value = false
  }
}
</script>
