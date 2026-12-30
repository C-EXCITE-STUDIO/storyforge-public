<template>
  <div class="max-w-[1100px] mx-auto p-5">
    <TimelinePanel v-if="multi" :key="multi.id" :session="multi" :project-id="projectId" @close="leaveMulti" />
    <div v-else>
    <div v-if="phase==='idle'" class="flex flex-wrap gap-2 mb-4">
      <Button variant="outline" :disabled="starting || !projectId" @click="sample()">載入《潮汐欠條》三線範例</Button>
      <label class="flex items-center gap-2 text-sm"><input type="checkbox" v-model="sampleReview" />範例開啟語義審稿（額外模型費用）</label>
      <select v-if="sessions.length" class="p-2 rounded-md border border-border bg-surface" aria-label="繼續推演" @change="resume($event.target.value)">
        <option value="">繼續已儲存的推演</option>
        <option v-for="s in sessions" :key="s.id" :value="s.id">{{ s.structure || 'LINEAR' }} · {{ s.current_round }}/{{ s.total_rounds }} · {{ s.created_at?.slice(0,16) }}</option>
      </select>
    </div>
    <!-- Phase: Idle (Config) -->
    <SimConfigForm
      v-if="phase === 'idle'"
      :profiles="profiles"
      :starting="starting"
      @start="startSim"
    />

    <!-- Phase: Running (Monitor) -->
    <SimRealtimeMonitor
      v-else-if="phase === 'running'"
      :simulation-id="simulationId"
      :current-round="currentRound"
      :total-rounds="totalRounds"
      :timeline-length="timeline.length"
      :elapsed-time="elapsedTime"
      :last-architect-reasoning="lastArchitectReasoning"
      :tree-data="treeData"
      :selected-node="selectedNode"
      :iterating="iterating"
      :logs="logs"
      :show-causal-graph="showCausalGraph"
      @stop="stopSim"
      @node-click="handleNodeClick"
      @step="iterateScene"
      @toggle-causal="showCausalGraph = !showCausalGraph"
    />

    <!-- Phase: Completed (Review) -->
    <SimReaderReview
      v-else-if="phase === 'completed'"
      :current-round="currentRound"
      :timeline-length="timeline.length"
      :feedbacks="readerFeedbacks"
      :evaluating="evaluatingReaders"
      @evaluate="triggerReaderEvaluation"
      @reset="resetSim"
      @go-to-audit="$router.push({ name: 'audit' })"
    />

    <!-- Phase: Error -->
    <div v-else-if="phase === 'error'" class="p-9 text-center bg-surface rounded-xl border border-border">
      <AlertTriangle :size="32" class="mb-3 text-error" />
      <h3 class="text-lg mb-2">模擬出錯</h3>
      <p class="text-secondary-foreground text-[13px] mb-4">{{ errorMsg }}</p>
      <Button variant="outline" @click="resetSim">重試</Button>
    </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'
import TimelinePanel from './components/TimelinePanel.vue'
import tide from '../../../examples/tide.json'
import { getSimulationSessions, getSimulationRounds, initSimulation, stepSimulation, evaluateByReaders, initMultiTimeline } from '../api/simulation'
import { AlertTriangle } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'

// Sub-components
import SimConfigForm from './components/SimConfigForm.vue'
import SimRealtimeMonitor from './components/SimRealtimeMonitor.vue'
import SimReaderReview from './components/SimReaderReview.vue'

const router = useRouter()
const store = useProjectStore()
const { projectData, projectId, profiles, timeline, simulationStatus: phase, currentSimulationId: simulationId } = storeToRefs(store)

// Local UI state
const starting = ref(false)
const iterating = ref(false)
const errorMsg = ref('')
const currentRound = ref(0)
const totalRounds = ref(0)
const treeData = ref({ name: 'Start', children: [] })
const selectedNode = ref(null)
const logs = ref([])
const startTime = ref(null)
const currentTime = ref(Date.now())
const evaluatingReaders = ref(false)
const readerFeedbacks = ref([])
const showCausalGraph = ref(false)
const lastArchitectReasoning = ref('')
const configState = ref(null)

let timer = null

// --- Tree Data Logic ---
const updateTreeData = () => {
  if (!timeline.value.length) {
    treeData.value = { name: 'Start', children: [] };
    return;
  }
  let root = { name: 'Start', children: [] };
  let current = root;
  timeline.value.forEach((entry, idx) => {
    const newNode = {
      name: `R${entry.round || idx + 1}`,
      ...entry,
      children: []
    };
    current.children.push(newNode);
    current = newNode;
  });
  treeData.value = root;
}

watch(timeline, () => {
  updateTreeData();
}, { deep: true });

const handleNodeClick = (nodeData) => {
  if (nodeData.name === 'Start') {
    selectedNode.value = null;
  } else {
    selectedNode.value = nodeData;
  }
}

// --- Timer Logic ---
const startTimer = () => {
  if (timer) clearInterval(timer)
  startTime.value = Date.now()
  currentTime.value = Date.now()
  timer = setInterval(() => {
    currentTime.value = Date.now()
  }, 1000)
}

const stopTimer = () => {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

const elapsedTime = computed(() => {
  if (!startTime.value) return '0:00'
  const diff = Math.floor((currentTime.value - startTime.value) / 1000)
  const m = Math.floor(diff / 60)
  const s = diff % 60
  return `${m}:${String(s).padStart(2, '0')}`
})

// --- Logging ---
const addLog = (msg, type = 'info') => {
  const now = new Date()
  logs.value.push({
    time: now.toLocaleTimeString('en-US', { hour12: false }),
    msg,
    type
  })
}

const sessions = ref([])
const multi = ref(null)
async function refreshSessions() {
  if (!projectId.value) return
  const id = projectId.value
  try {
    const { data } = await getSimulationSessions(id)
    if (id === projectId.value) sessions.value = data.filter(s => s.structure !== 'PRISM')
  } catch (e) { store.addToast(e.message, 'error') }
}
function openMulti(data) {
  multi.value = { ...data, id: data.session_id || data.id, structure: data.narrative_structure || data.structure }
}
function leaveMulti() {
  multi.value = null
  refreshSessions()
}
const sampleReview = ref(false)
async function sample() {
  starting.value = true
  try {
    const { data } = await initMultiTimeline({
      ...tide, project_id: projectId.value,
      storyline_configs: tide.storyline_configs.map(sl => ({ ...sl, semantic_review: sampleReview.value }))
    })
    openMulti(data)
  } catch (e) { store.addToast(e.message, 'error') }
  finally { starting.value = false }
}
async function resume(id) {
  const s = sessions.value.find(item => item.id === id)
  if (!s) return
  if (s.engine === 'timeline-v1') return openMulti(s)
  try {
    const { data } = await getSimulationRounds(id)
    store.setTimeline(data.map(r => ({_id:r.id, round:r.round_num, content:r.narrative, key_developments:[]})))
    store.setSimulationId(id)
    currentRound.value = s.current_round
    totalRounds.value = s.total_rounds
    configState.value = null
    store.setSimulationStatus(s.status === 'COMPLETED' ? 'completed' : 'running')
    if (s.status !== 'COMPLETED') startTimer()
  } catch (e) { store.addToast(e.message, 'error') }
}
watch(projectId, () => {
  multi.value = null
  sessions.value = []
  refreshSessions()
}, { immediate: true })

// --- Simulation Logic ---
const startSim = async (config) => {
  configState.value = config
  starting.value = true
  errorMsg.value = ''
  try {
    const worldContext = projectData.value?.desc || projectData.value?.world_context || ''
    const graphId = projectData.value?.graph_id || ''
    const premise = config.narrativeDirection || config.initialEvent || ''

    const tSpine = config.thematicSpine.primary_theme ? {
      primary_theme: config.thematicSpine.primary_theme,
      sub_themes: config.subThemesStr ? config.subThemesStr.split(',').map(s => s.trim()) : []
    } : null

    const slConfigs = (config.storylineConfigs || [])
      .filter(sl => sl.title)
      .map(sl => ({
        title: sl.title,
        semantic_review: !!sl.semanticReview,
        facts: (sl.facts || '').split('\n').map(x => x.trim()).filter(Boolean),
        forbidden: (sl.forbidden || '').split('\n').map(x => x.trim()).filter(Boolean),
        hooks: (sl.hooks || []).map(h => ({ ...h, early_markers: (h.early || '').split(/[,，、]/).map(x=>x.trim()).filter(Boolean), requires: (h.deps || '').split(/[,，、]/).map(x=>x.trim()).filter(Boolean) })),
        era: sl.era,
        active_characters: sl.actors?.trim() ? sl.actors.split(/[,，、]/).map(s => s.trim()).filter(Boolean) : profiles.value.map(p => p.name || p),
        narrative_style: (sl.pov || sl.prose) ? {
          pov: sl.pov || config.narrativeStyle.pov,
          prose: sl.prose || config.narrativeStyle.prose,
          pacing: config.narrativeStyle.pacing
        } : null,
        world_context_override: sl.world_context_override || ''
      }))

    const useMultiTimeline = config.narrativeStructure !== 'LINEAR'
    if (useMultiTimeline && !slConfigs.length) throw new Error('請先新增時間線並填寫名稱')
    let sid, data

    if (useMultiTimeline) {
      const res = await initMultiTimeline({
        project_id: projectId.value,
        graph_id: graphId,
        profiles: profiles.value,
        world_context: worldContext,
        story_premise: premise,
        narrative_style: config.narrativeStyle,
        narrative_structure: config.narrativeStructure,
        total_rounds: config.maxRounds,
        storyline_configs: slConfigs,
        thematic_spine: tSpine
      })
      data = res.data?.data || res.data || res
      openMulti(data)
      return
    } else {
      const res = await initSimulation({
        project_id: projectId.value,
        graph_id: graphId,
        world_context: worldContext,
        story_premise: premise,
        total_rounds: config.maxRounds,
        profiles: profiles.value,
        foreshadowings: [],
        narrative_style: config.narrativeStyle
      })
      data = res.data?.data || res.data || res
      sid = data.session_id
    }

    if (!sid) throw new Error(data.error || '未取得 session_id')

    store.setTimeline([])
    store.setSimulationId(sid)
    totalRounds.value = data.total_rounds || config.maxRounds
    store.setSimulationStatus('running')
    startTimer()
    currentRound.value = 0
    addLog(`模擬會話已建立: ${sid}`)

    await doStep()
  } catch (e) {
    errorMsg.value = e.message || '未知錯誤'
    store.setSimulationStatus('error')
    addLog(`啟動失敗: ${e.message}`, 'error')
  } finally {
    starting.value = false
  }
}

const doStep = async () => {
  iterating.value = true
  addLog('正在調度敘事引擎...')

  const currentItem = {
    _id: `r${currentRound.value + 1}-${Date.now()}`,
    round: currentRound.value + 1,
    content: '',
    character: '',
    action_type: 'ACT',
    key_developments: []
  }

  const currentTimeline = [...timeline.value, currentItem]
  store.setTimeline(currentTimeline)

  try {
    const { data } = await stepSimulation({
      session_id: simulationId.value,
      project_id: projectId.value,
      expected_round: currentRound.value,
      director_interventions: { narrative_direction: configState.value?.narrativeDirection || '' }
    })
    if (!data?.narrative) throw new Error('本輪沒有生成正文')
    currentItem.content = data.narrative
    currentItem.key_developments = data.key_developments || []
    currentRound.value = data.round_num
    store.setTimeline([...currentTimeline])
    addLog(`Round ${currentRound.value} 完成`)
    if (data.is_completed || currentRound.value >= totalRounds.value) {
      store.setSimulationStatus('completed')
      stopTimer()
      addLog('模擬完整結束')
    }
  } catch (e) {
    store.setTimeline(currentTimeline.slice(0, -1))
    errorMsg.value = e.message
    addLog(`生成失敗: ${e.message}`, 'error')
  } finally {
    iterating.value = false
  }
}

const iterateScene = async () => {
  if (currentRound.value >= totalRounds.value) return
  await doStep()
}

const stopSim = () => {
  store.setSimulationStatus('completed')
  stopTimer()
  addLog('模擬已手動停止')
}

const resetSim = () => {
  refreshSessions()
  store.setSimulationStatus('idle')
  currentRound.value = 0
  totalRounds.value = 0
  store.setTimeline([])
  logs.value = []
  store.setSimulationId(null)
  startTime.value = null
  readerFeedbacks.value = []
  lastArchitectReasoning.value = ''
}

const triggerReaderEvaluation = async () => {
  if (!simulationId.value) return
  evaluatingReaders.value = true
  try {
    const res = await evaluateByReaders({ session_id: simulationId.value })
    const data = res.data?.data || res.data || res
    if (Array.isArray(data)) readerFeedbacks.value = data
    addLog(`模擬讀者已給出反饋`)
  } catch (e) {
    addLog(`讀者評價失敗: ${e.message}`, 'error')
  } finally {
    evaluatingReaders.value = false
  }
}

onUnmounted(() => {
  stopTimer()
})
</script>
