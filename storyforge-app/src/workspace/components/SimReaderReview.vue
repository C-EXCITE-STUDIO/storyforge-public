<template>
  <div class="flex flex-col gap-6 w-full">
    <div class="p-9 text-center bg-surface rounded-xl border border-border">
      <CheckCircle :size="40" class="mb-3 text-success" />
      <h2 class="font-display text-2xl mb-2">模擬完成</h2>
      <p class="text-secondary-foreground mb-5">
        共 {{ currentRound }} 輪模擬，{{ timelineLength }} 個敘事事件
      </p>
      <div class="flex gap-2 justify-center flex-wrap">
        <Button @click="showNarrative = !showNarrative">
          {{ showNarrative ? '收起全文' : '閱讀全文' }}
        </Button>
        <Button variant="outline" @click="handleExport" :disabled="exporting">
          {{ exporting ? '匯出中...' : '匯出到 Vault' }}
        </Button>
        <Button variant="outline" @click="$emit('evaluate')" :disabled="evaluating">
          <span v-if="evaluating" class="w-2 h-2 bg-accent rounded-full animate-pulse inline-block"></span>
          {{ evaluating ? '讀者閱讀中...' : '盲測：召喚模擬讀者' }}
        </Button>
        <Button variant="outline" @click="$emit('reset')">重新模擬</Button>
        <Button variant="outline" @click="loadHistory" v-if="!showHistory">歷史模擬</Button>
      </div>
      <p v-if="exportResult" class="mt-3 text-xs" :class="exportError ? 'text-error' : 'text-success'">{{ exportResult }}</p>
    </div>

    <!-- Narrative Full Text -->
    <div v-if="showNarrative" class="bg-surface border border-border rounded-xl p-6">
      <div class="flex justify-between items-center mb-4">
        <h3 class="text-lg mb-2">敘事全文</h3>
        <span class="text-xs text-muted-foreground font-mono" v-if="rounds.length">{{ rounds.length }} 輪 | {{ totalChars }} 字</span>
      </div>
      <div v-if="loadingRounds" class="text-center text-muted-foreground p-8 text-[13px]">載入中...</div>
      <div v-else-if="rounds.length === 0" class="text-center text-muted-foreground p-8 text-[13px]">尚未讀取到敘事文本</div>
      <div v-else class="flex flex-col gap-6 max-h-[60vh] overflow-y-auto">
        <div v-for="r in rounds" :key="r.id" class="border-b border-border/50 pb-5 last:border-b-0">
          <div class="flex gap-3 items-center mb-2.5">
            <span class="text-[13px] font-bold text-accent font-mono bg-surface-alt px-2.5 py-0.5 rounded-sm border border-border">R{{ r.round_num }}</span>
            <span class="text-[11px] text-muted-foreground">{{ (r.narrative || '').length }} 字</span>
          </div>
          <div v-if="r.narrative" class="text-sm leading-relaxed text-foreground whitespace-pre-wrap">{{ r.narrative }}</div>
          <div v-else class="text-[13px] text-muted-foreground italic">（本輪無敘事文本）</div>
        </div>
      </div>
    </div>

    <!-- History Sessions -->
    <div v-if="showHistory" class="bg-surface border border-border rounded-xl p-6">
      <div class="flex justify-between items-center mb-4">
        <h3 class="text-lg mb-2">歷史模擬</h3>
        <Button variant="outline" class="text-xs" @click="showHistory = false">關閉</Button>
      </div>
      <div v-if="loadingHistory" class="text-center text-muted-foreground p-8 text-[13px]">載入中...</div>
      <div v-else-if="historySessions.length === 0" class="text-center text-muted-foreground p-8 text-[13px]">尚無歷史模擬</div>
      <div v-else class="flex flex-col gap-2 max-h-[300px] overflow-y-auto">
        <div v-for="s in historySessions" :key="s.id" class="flex justify-between items-center p-3 px-4 bg-surface-alt rounded-md border border-border/50 cursor-pointer transition-colors hover:border-accent" @click="loadSessionRounds(s.id)">
          <div class="flex gap-3 items-center">
            <span class="text-xs font-mono text-foreground">{{ s.id }}</span>
            <span class="text-[11px] text-muted-foreground">{{ s.total_rounds }} 輪 | {{ s.created_at?.slice(0, 10) || 'N/A' }}</span>
          </div>
          <span class="text-[11px] font-semibold px-2 py-0.5 rounded-sm" :class="s.status === 'completed' ? 'bg-success/10 text-success' : 'bg-accent/10 text-accent'">{{ s.status }}</span>
        </div>
      </div>
    </div>

    <!-- Reader Feedbacks Display -->
    <div v-if="feedbacks.length > 0" class="bg-surface border border-border rounded-xl p-6">
      <h3 class="text-lg mb-4">模擬讀者反饋</h3>
      <div class="grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-4">
        <div v-for="(fb, i) in feedbacks" :key="i" class="bg-surface-alt rounded-md p-4 flex flex-col gap-2 border border-border/50">
          <div class="flex justify-between items-center border-b border-border pb-2">
            <span class="text-[13px] font-bold text-foreground">{{ fb.persona?.split(' ')[0] || '讀者' }}</span>
            <span class="text-sm font-extrabold font-mono" :class="getScoreClass(fb.score) === 'score-high' ? 'text-success' : getScoreClass(fb.score) === 'score-mid' ? 'text-accent' : 'text-error'">{{ fb.score }}分</span>
          </div>
          <div class="text-[13px] leading-relaxed text-secondary-foreground italic flex-grow">"{{ fb.comment }}"</div>
          <div class="mt-1 text-[11px] text-muted-foreground bg-accent/20 px-2 py-1 rounded-sm self-start">焦點: {{ fb.focus_area }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { CheckCircle } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'
import { getSimulationRounds, getSimulationSessions, exportToVault } from '../../api/simulation'
import { useProjectStore } from '../../store/projectStore'
import { storeToRefs } from 'pinia'

const props = defineProps({
  currentRound: Number,
  timelineLength: Number,
  feedbacks: { type: Array, default: () => [] },
  evaluating: Boolean
})

defineEmits(['go-to-audit', 'reset', 'evaluate'])

const store = useProjectStore()
const { projectId, currentSimulationId: simulationId } = storeToRefs(store)

// Narrative display
const showNarrative = ref(false)
const rounds = ref([])
const loadingRounds = ref(false)

// History
const showHistory = ref(false)
const historySessions = ref([])
const loadingHistory = ref(false)

// Export
const exporting = ref(false)
const exportResult = ref('')
const exportError = ref(false)

const totalChars = computed(() => rounds.value.reduce((sum, r) => sum + (r.narrative || '').length, 0))

// Auto-load rounds when showing narrative
const loadRounds = async (sid) => {
  if (!sid) return
  loadingRounds.value = true
  try {
    const res = await getSimulationRounds(sid)
    const data = res.data?.data || res.data || res
    if (Array.isArray(data)) rounds.value = data
  } catch (e) {
    console.error('載入輪次失敗:', e)
  } finally {
    loadingRounds.value = false
  }
}

// Watch showNarrative
import { watch } from 'vue'
watch(showNarrative, async (v) => {
  if (v && rounds.value.length === 0) {
    await loadRounds(simulationId.value)
  }
})

const loadHistory = async () => {
  showHistory.value = true
  loadingHistory.value = true
  try {
    const res = await getSimulationSessions(projectId.value)
    const data = res.data?.data || res.data || res
    if (Array.isArray(data)) historySessions.value = data
  } catch (e) {
    console.error('載入歷史失敗:', e)
  } finally {
    loadingHistory.value = false
  }
}

const loadSessionRounds = async (sid) => {
  showNarrative.value = true
  await loadRounds(sid)
  showHistory.value = false
}

const handleExport = async () => {
  if (!simulationId.value || !projectId.value) return
  exporting.value = true
  exportResult.value = ''
  exportError.value = false
  try {
    const res = await exportToVault({
      session_id: simulationId.value,
      project_id: projectId.value
    })
    const data = res.data?.data || res.data || res
    const path = data.filepath || data.path || ''
    exportResult.value = path ? `已匯出到: ${path}` : '匯出成功'
  } catch (e) {
    exportError.value = true
    exportResult.value = `匯出失敗: ${e.response?.data?.error || e.message}`
  } finally {
    exporting.value = false
  }
}

const getScoreClass = (score) => {
  if (score >= 80) return 'score-high'
  if (score >= 60) return 'score-mid'
  return 'score-low'
}
</script>
