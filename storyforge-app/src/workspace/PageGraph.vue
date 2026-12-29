<template>
  <div class="flex flex-col h-[calc(100vh-80px)] relative">
    <!-- Top toolbar -->
    <div class="flex justify-between items-center px-5 py-3 border-b border-border bg-surface-glass/80 backdrop-blur-xs shrink-0">
      <div class="flex items-baseline gap-3">
        <h2 class="font-display text-lg font-bold text-foreground">知識圖譜白板</h2>
        <span class="font-mono text-[11px] text-muted-foreground">
          {{ nodeCount }} 節點 · {{ edgeCount }} 邊
        </span>
      </div>

      <div class="flex gap-1.5">
        <!-- Layer toggles -->
        <button
          v-for="layer in layers"
          :key="layer.key"
          class="flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs border border-border bg-transparent text-muted-foreground cursor-pointer transition-all duration-200 hover:border-border-glow hover:text-secondary-foreground"
          :class="{ '!bg-[rgba(201,169,89,0.1)] !border-accent !text-accent': activeLayers.has(layer.key) }"
          @click="toggleLayer(layer.key)"
          :title="layer.desc"
        >
          <span class="text-[13px]">{{ layer.icon }}</span>
          <span>{{ layer.label }}</span>
        </button>
      </div>

      <div class="flex gap-2">
        <button class="w-8 h-8 rounded-full border border-border bg-transparent text-muted-foreground cursor-pointer flex items-center justify-center text-base transition-all duration-200 hover:border-accent hover:text-accent" @click="showCausalDialog = true" title="因果追蹤">
          ⇌
        </button>
        <button class="w-8 h-8 rounded-full border border-border bg-transparent text-muted-foreground cursor-pointer flex items-center justify-center text-base transition-all duration-200 hover:border-accent hover:text-accent" @click="showRescanModal = true" title="重新掃描章節">
          ⟳
        </button>
        <button class="w-8 h-8 rounded-full border border-border bg-transparent text-muted-foreground cursor-pointer flex items-center justify-center text-base transition-all duration-200 hover:border-accent hover:text-accent"
          :class="{ '!border-accent !text-accent !bg-[rgba(201,169,89,0.1)]': showEventLog }"
          @click="showEventLog = !showEventLog" title="變動日誌">
          ☰
        </button>
        <button class="w-8 h-8 rounded-full border border-border bg-transparent text-muted-foreground cursor-pointer flex items-center justify-center text-base transition-all duration-200 hover:border-accent hover:text-accent disabled:opacity-50 disabled:cursor-not-allowed" @click="refreshAll" :disabled="loading" title="刷新數據">
          <span :class="{ 'animate-spin inline-block': loading }">↻</span>
        </button>
      </div>
    </div>

    <!-- Canvas + Detail Panel -->
    <div class="flex-1 relative overflow-hidden">
      <div class="w-full h-full overflow-hidden">
        <StoryCanvas
          :graphData="graphData"
          :factions="factions"
          :events="events"
          :loading="loading"
          :activeLayers="activeLayers"
          @node-selected="onSelectItem"
          @edge-selected="onSelectItem"
        />
      </div>

      <DetailPanel
        :selectedItem="selectedItem"
        @close="selectedItem = null"
      />
    </div>

    <!-- Rescan Modal -->
    <Teleport to="body">
      <div v-if="showRescanModal" class="fixed inset-0 bg-black/30 flex items-center justify-center z-[100]" @click.self="showRescanModal = false">
        <Card class="w-[420px] max-h-[70vh] overflow-y-auto p-5">
          <div class="flex justify-between items-center mb-4">
            <h3 class="text-base font-semibold">重新掃描章節</h3>
            <button class="w-7 h-7 rounded-full border border-border bg-transparent text-muted-foreground cursor-pointer flex items-center justify-center text-sm transition-all duration-200 hover:border-accent hover:text-accent" @click="showRescanModal = false">✕</button>
          </div>
          <p class="text-[13px] text-secondary-foreground mb-3">選擇要重新 NER 的章節，圖譜將增量更新。</p>
          <div v-if="rescanChapters.length" class="flex flex-col gap-1 max-h-[300px] overflow-y-auto">
            <button
              v-for="ch in rescanChapters"
              :key="ch.chapter_num"
              class="flex items-center gap-2 px-3 py-2 border border-border rounded-md bg-transparent cursor-pointer transition-all duration-150 text-foreground hover:border-accent hover:bg-[rgba(201,169,89,0.05)] disabled:opacity-50 disabled:cursor-not-allowed"
              :disabled="rescanning === ch.chapter_num"
              @click="doRescan(ch.chapter_num)"
            >
              <span class="font-mono text-xs">Ch.{{ ch.chapter_num }}</span>
              <span class="flex-1 text-left pl-2 text-[13px]">{{ ch.title }}</span>
              <Badge variant="secondary">{{ ch.status }}</Badge>
            </button>
          </div>
          <div v-else class="text-muted-foreground text-[13px] p-4 text-center">
            暫無章節。請先在章節管理頁上傳文本。
          </div>
          <div v-if="rescanResult" class="mt-3 p-2.5 bg-surface-alt rounded-md text-xs font-mono">
            {{ rescanResult }}
          </div>
        </Card>
      </div>
    </Teleport>

    <!-- Event Log Slide-out -->
    <Transition name="slide">
      <div v-if="showEventLog" class="absolute right-4 top-[60px] w-[340px] max-h-[calc(100vh-140px)] overflow-y-auto p-4 z-20 shadow-[-2px_4px_20px_rgba(0,0,0,0.08)] bg-card border border-border rounded-xl">
        <div class="flex justify-between items-center mb-3">
          <h4 class="text-sm font-semibold">變動日誌</h4>
          <button class="w-6 h-6 rounded-full border border-border bg-transparent text-muted-foreground cursor-pointer flex items-center justify-center text-xs transition-all duration-200 hover:border-accent hover:text-accent" @click="showEventLog = false">✕</button>
        </div>
        <div v-if="graphEvents.length === 0" class="text-muted-foreground text-[13px]">暫無變動記錄</div>
        <div v-for="evt in graphEvents" :key="evt.id" class="flex items-center gap-2 py-1.5 border-b border-border last:border-b-0 text-xs">
          <span class="font-mono text-[10px] font-bold px-1.5 py-px rounded shrink-0"
            :class="{
              'bg-[rgba(34,197,94,0.1)] text-[#22c55e]': evt.event_type?.toLowerCase() === 'add',
              'bg-[rgba(59,130,246,0.1)] text-[#3b82f6]': evt.event_type?.toLowerCase() === 'update',
              'bg-[rgba(239,68,68,0.1)] text-[#ef4444]': evt.event_type?.toLowerCase() === 'delete',
              'bg-[rgba(201,169,89,0.15)] text-accent': evt.event_type?.toLowerCase() === 'rebuild',
            }">
            {{ evt.event_type }}
          </span>
          <span class="flex-1 text-secondary-foreground overflow-hidden text-ellipsis whitespace-nowrap">
            <template v-if="evt.event_type === 'REBUILD'">Ch.{{ evt.chapter_num }} 重建</template>
            <template v-else-if="evt.event_type === 'ADD'">+{{ evt.entity_type }} {{ evt.delta?.name || evt.entity_id }}</template>
            <template v-else-if="evt.event_type === 'DELETE'">-{{ evt.entity_type }} {{ evt.delta?.name || evt.entity_id }}</template>
            <template v-else>{{ evt.entity_type }} {{ evt.entity_id }}</template>
          </span>
          <span class="font-mono text-[10px] text-muted-foreground shrink-0">{{ formatTime(evt.created_at) }}</span>
        </div>
      </div>
    </Transition>

    <!-- Causal Tracing Dialog -->
    <Teleport to="body">
      <div v-if="showCausalDialog" class="fixed inset-0 bg-black/30 flex items-center justify-center z-[100]" @click.self="showCausalDialog = false">
        <Card class="w-[480px] max-h-[70vh] overflow-y-auto p-5">
          <div class="flex justify-between items-center mb-4">
            <h3 class="text-base font-semibold">因果追蹤</h3>
            <button class="w-7 h-7 rounded-full border border-border bg-transparent text-muted-foreground cursor-pointer flex items-center justify-center text-sm transition-all duration-200 hover:border-accent hover:text-accent" @click="showCausalDialog = false">✕</button>
          </div>
          <div class="flex gap-2 mb-3">
            <label class="flex-1 m-0 text-xs font-medium text-secondary-foreground">
              起點 Node ID
              <input v-model="causalQuery.source" placeholder="輸入節點 ID" class="mt-1 w-full bg-surface border border-border rounded-md px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:border-accent" />
            </label>
            <label class="flex-1 m-0 text-xs font-medium text-secondary-foreground">
              終點 Node ID（可選）
              <input v-model="causalQuery.target" placeholder="留空則只做追蹤" class="mt-1 w-full bg-surface border border-border rounded-md px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:border-accent" />
            </label>
          </div>
          <div class="flex gap-2 mb-3">
            <select v-model="causalQuery.direction" class="px-2.5 py-1.5 border border-border rounded-md text-xs bg-surface text-foreground focus:outline-none focus:border-accent">
              <option value="forward">正向追蹤</option>
              <option value="backward">反向追蹤</option>
            </select>
            <Button @click="runCausalTrace" :disabled="causalLoading" size="sm">
              {{ causalLoading ? '查詢中...' : '執行' }}
            </Button>
          </div>
          <div v-if="causalResult?.length" class="max-h-[300px] overflow-y-auto">
            <div v-for="(step, i) in causalResult" :key="i" class="p-2 border-b border-border text-xs">
              <div class="flex gap-2 items-center mb-1">
                <span class="font-mono text-accent">{{ step.node_id?.slice(-8) }}</span>
                <span class="text-muted-foreground">{{ step.causal_type }} ({{ step.strength }})</span>
              </div>
              <div class="text-secondary-foreground">{{ step.event_summary }}</div>
            </div>
          </div>
          <div v-if="causalPaths?.length" class="mt-3">
            <h4 class="text-[13px] font-semibold mb-2">路徑 ({{ causalPaths.length }})</h4>
            <div v-for="(path, i) in causalPaths" :key="i" class="text-[11px] font-mono text-muted-foreground mb-1">
              {{ path.map(id => id.slice(-6)).join(' → ') }}
            </div>
          </div>
        </Card>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useProjectStore } from '../store/projectStore'
import StoryCanvas from '../components/canvas/StoryCanvas.vue'
import DetailPanel from './DetailPanel.vue'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const route = useRoute()
const projectStore = useProjectStore()
const { graphData, graphLoading, factions, events } = storeToRefs(projectStore)

const projectId = computed(() => route.params.projectId)
const loading = computed(() => !!graphLoading.value)
const selectedItem = ref(null)

// Rescan state
const showRescanModal = ref(false)
const rescanChapters = ref([])
const rescanning = ref(null)
const rescanResult = ref('')

// Event log state
const showEventLog = ref(false)
const graphEvents = ref([])

// Causal tracing state
const showCausalDialog = ref(false)
const causalQuery = ref({ source: '', target: '', direction: 'forward' })
const causalLoading = ref(false)
const causalResult = ref([])
const causalPaths = ref([])

// Layer system
const activeLayers = reactive(new Set(['graph', 'faction', 'timeline']))

const layers = [
  { key: 'graph', label: '關係圖', icon: '◉', desc: '知識圖譜實體與關係' },
  { key: 'faction', label: '勢力', icon: '⚔', desc: '勢力/組織/陣營' },
  { key: 'timeline', label: '時間線', icon: '◈', desc: '事件與因果鏈' },
]

function toggleLayer(key) {
  if (activeLayers.has(key)) {
    activeLayers.delete(key)
  } else {
    activeLayers.add(key)
  }
}

// Stats
const nodeCount = computed(() => {
  let count = graphData.value?.nodes?.length || 0
  if (activeLayers.has('faction')) count += factions.value.length
  if (activeLayers.has('timeline')) count += events.value.length
  return count
})

const edgeCount = computed(() => graphData.value?.edges?.length || 0)

// Actions
function refreshAll() {
  projectStore.refreshGraph()
  if (showEventLog.value) loadEvents()
}

function onSelectItem(item) {
  selectedItem.value = item
}

// ── Rescan ──
async function loadRescanChapters() {
  if (!projectId.value) return
  try {
    const res = await fetch(`http://127.0.0.1:5001/api/chapter/${encodeURIComponent(projectId.value)}/chapters`)
    const data = await res.json()
    if (data.success) rescanChapters.value = data.data || []
  } catch (e) {
    console.error('[PageGraph] Load chapters failed:', e)
  }
}

async function doRescan(chapterNum) {
  rescanning.value = chapterNum
  rescanResult.value = '正在重新掃描...'
  try {
    const res = await fetch('http://127.0.0.1:5001/api/graph/rebuild-chapter', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id: projectId.value, chapter_num: chapterNum }),
    })
    const data = await res.json()
    if (data.success) {
      const r = data.data
      rescanResult.value = `完成：+${r.added} 新增 -${r.removed} 移除 ~${r.updated} 更新 +${r.edges_added} 邊`
      projectStore.refreshGraph()
      if (showEventLog.value) loadEvents()
    } else {
      rescanResult.value = `失敗：${data.error}`
    }
  } catch (e) {
    rescanResult.value = `錯誤：${e.message}`
  } finally {
    rescanning.value = null
  }
}

// ── Event log ──
async function loadEvents() {
  if (!projectId.value) return
  try {
    const res = await fetch(`http://127.0.0.1:5001/api/graph/events?project_id=${projectId.value}&limit=30`)
    const data = await res.json()
    if (data.success) graphEvents.value = data.data || []
  } catch (e) {
    console.error('[PageGraph] Load events failed:', e)
  }
}

function formatTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}

// Watch modal open to load chapters
watch(showRescanModal, (v) => { if (v) loadRescanChapters() })
watch(showEventLog, (v) => { if (v) loadEvents() })

// ── Causal tracing ──
async function runCausalTrace() {
  if (!causalQuery.value.source) return
  causalLoading.value = true
  causalResult.value = []
  causalPaths.value = []

  const BASE = (typeof window !== 'undefined' && window.__TAURI__) ? 'http://127.0.0.1:5001' : 'http://localhost:5001'

  try {
    // Traverse
    const traceRes = await fetch(`${BASE}/api/causal/traverse`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        node_id: causalQuery.value.source,
        session_id: causalQuery.value.source,  // approximate
        direction: causalQuery.value.direction,
        max_hops: 5,
      }),
    })
    const traceData = await traceRes.json()
    if (traceData.success) causalResult.value = traceData.data || []

    // Path finding if target provided
    if (causalQuery.value.target) {
      const pathRes = await fetch(`${BASE}/api/causal/paths?source=${causalQuery.value.source}&target=${causalQuery.value.target}&session_id=${causalQuery.value.source}`)
      const pathData = await pathRes.json()
      if (pathData.success) causalPaths.value = pathData.data?.paths || []
    }
  } catch (e) {
    console.error('[PageGraph] Causal trace failed:', e)
  } finally {
    causalLoading.value = false
  }
}

onMounted(() => { if (showEventLog.value) loadEvents() })
</script>

<style scoped>
.slide-enter-active, .slide-leave-active { transition: transform 0.2s ease, opacity 0.2s ease; }
.slide-enter-from, .slide-leave-to { transform: translateX(20px); opacity: 0; }
</style>
