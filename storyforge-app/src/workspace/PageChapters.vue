<template>
  <div class="max-w-[900px]">
    <div class="flex justify-between items-center mb-5">
      <h2 class="font-display text-[28px]">章節管理</h2>
      <span class="font-mono text-xs text-muted-foreground">{{ chapters.length }} chapters · {{ totalWords }} words</span>
    </div>
    <div v-if="loading" class="text-center py-12 text-muted-foreground">載入中...</div>
    <Card v-else-if="!chapters.length" class="text-center py-12">
      <p class="text-muted-foreground">暫無章節。上傳文本後系統會自動建立章節。</p>
    </Card>
    <div v-else class="flex flex-col gap-2">
      <Card
        v-for="(ch, i) in chapters"
        :key="ch.id"
        class="flex items-center gap-4 px-4 py-3 cursor-pointer transition-all duration-150"
        :class="{ 'border-accent bg-[rgba(201,169,89,0.05)]': selected?.id === ch.id }"
        @click="selected = ch"
      >
        <div class="w-8 h-8 rounded-full flex items-center justify-center text-[13px] font-bold font-mono bg-surface-alt text-secondary-foreground shrink-0">
          {{ i + 1 }}
        </div>
        <div class="flex-1">
          <div class="text-sm font-semibold mb-1">{{ ch.title || `Chapter ${ch.order_index || i + 1}` }}</div>
          <div class="flex gap-2 items-center">
            <Badge :variant="statusBadgeVariant(ch.status)">{{ ch.status }}</Badge>
            <span v-if="ch.word_count" class="text-[11px] text-muted-foreground font-mono">{{ ch.word_count }} 字</span>
          </div>
        </div>
      </Card>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const route = useRoute()
const projectId = computed(() => route.params.projectId)

const loading = ref(false)
const chapters = ref([])
const selected = ref(null)

const totalWords = computed(() => chapters.value.reduce((sum, ch) => sum + (ch.word_count || 0), 0))

function statusBadgeVariant(status) {
  const map = {
    uploaded: 'secondary',
    extracting: 'default',
    ner_done: 'default',
    graph_updated: 'success',
    failed: 'destructive',
  }
  return map[status] || 'secondary'
}

async function loadChapters() {
  if (!projectId.value) return
  loading.value = true
  try {
    const res = await fetch(`http://127.0.0.1:5001/api/chapter/${encodeURIComponent(projectId.value)}/chapters`)
    const data = await res.json()
    if (data.success) {
      chapters.value = data.data || []
    }
  } catch (e) {
    console.error('[Chapters] Load failed:', e)
  } finally {
    loading.value = false
  }
}

onMounted(loadChapters)
</script>
