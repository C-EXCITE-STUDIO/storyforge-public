<template>
  <div class="flex flex-col h-full overflow-hidden">
    <!-- Header -->
    <div class="px-6 pt-5 pb-3 border-b border-border">
      <h2 class="font-display text-xl text-text mb-1">AI 草稿寫作</h2>
      <p class="text-[13px] text-text-muted">基於知識圖譜與角色建模，生成高品質敘事草稿</p>
    </div>

    <div class="flex flex-1 overflow-hidden">
      <!-- Left: Scene list -->
      <aside class="w-[260px] border-r border-border flex flex-col overflow-y-auto bg-surface-glass/80">
        <div class="flex justify-between items-center px-4 py-3 border-b border-border">
          <h3 class="text-[13px] font-semibold">場景列表</h3>
          <button
            class="w-7 h-7 flex items-center justify-center border border-border rounded-md bg-surface text-text cursor-pointer text-base transition-all duration-150 hover:border-accent hover:text-accent"
            @click="showNewScene = true"
            title="新建場景"
          >+</button>
        </div>
        <div class="flex-1 overflow-y-auto p-2" v-if="scenes.length">
          <div
            v-for="s in scenes"
            :key="s.id"
            class="px-3 py-2.5 rounded-md cursor-pointer transition-[background] duration-150 mb-1 border border-transparent hover:bg-surface"
            :class="{ 'bg-accent/8 !border-accent': selectedScene?.id === s.id }"
            @click="selectScene(s)"
          >
            <div class="text-[13px] font-semibold font-mono text-text">場景 #{{ s.id.slice(-6) }}</div>
            <div class="flex gap-2 mt-1 text-[11px] font-mono text-text-muted">
              <span class="px-1.5 rounded-full text-[10px] font-semibold" :class="statusClass(s.status)">{{ statusLabel(s.status) }}</span>
              <span v-if="s.iteration_count">{{ s.iteration_count }} 輪</span>
              <span v-if="s.last_score != null">{{ s.last_score }}/10</span>
            </div>
            <div class="text-xs text-text-muted mt-1 overflow-hidden text-ellipsis whitespace-nowrap">{{ s.base_context }}</div>
          </div>
        </div>
        <div v-else class="py-10 px-5 text-center text-text-muted">
          <p class="mb-3">尚無場景</p>
          <Button @click="showNewScene = true">新建場景</Button>
        </div>
      </aside>

      <!-- Center: Draft area -->
      <main class="flex-1 overflow-y-auto px-6 py-5">
        <!-- New scene form -->
        <div v-if="showNewScene" class="max-w-[600px]">
          <h3 class="text-base mb-4">新建場景</h3>
          <label class="block text-[13px] font-medium text-secondary-foreground mb-3">
            場景背景
            <textarea
              v-model="newScene.base_context"
              rows="4"
              placeholder="描述場景的時空背景、氛圍..."
              class="block w-full mt-1 px-3 py-2 border border-border rounded-md text-[13px] bg-surface text-text font-[inherit] resize-y focus:outline-none focus:border-accent"
            ></textarea>
          </label>
          <div class="flex gap-3">
            <label class="block text-[13px] font-medium text-secondary-foreground mb-3 flex-1">
              主題
              <input
                v-model="newScene.theme"
                placeholder="例如：背叛與救贖"
                class="block w-full mt-1 px-3 py-2 border border-border rounded-md text-[13px] bg-surface text-text font-[inherit] focus:outline-none focus:border-accent"
              />
            </label>
            <label class="block text-[13px] font-medium text-secondary-foreground mb-3 flex-1">
              基調
              <input
                v-model="newScene.tone"
                placeholder="例如：沉重、懸疑"
                class="block w-full mt-1 px-3 py-2 border border-border rounded-md text-[13px] bg-surface text-text font-[inherit] focus:outline-none focus:border-accent"
              />
            </label>
          </div>
          <label class="block text-[13px] font-medium text-secondary-foreground mb-3">
            必須包含的元素（每行一個）
            <textarea
              v-model="newScene.must_include_text"
              rows="2"
              placeholder="例如：角色對話&#10;場景轉換"
              class="block w-full mt-1 px-3 py-2 border border-border rounded-md text-[13px] bg-surface text-text font-[inherit] resize-y focus:outline-none focus:border-accent"
            ></textarea>
          </label>
          <label class="block text-[13px] font-medium text-secondary-foreground mb-3">
            混亂度 ({{ newScene.chaos_level }})
            <input
              type="range"
              v-model.number="newScene.chaos_level"
              min="0"
              max="1"
              step="0.1"
              class="block w-full mt-1 p-0 border-none bg-transparent"
            />
          </label>
          <div class="flex gap-2 mt-4">
            <Button variant="outline" @click="showNewScene = false">取消</Button>
            <Button @click="startDrafting">開始生成</Button>
          </div>
        </div>

        <!-- Streaming draft display -->
        <div v-else-if="isStreaming || draftText" class="max-w-[800px]">
          <!-- Progress bar -->
          <div class="mb-4" v-if="isStreaming">
            <div class="h-1 bg-border rounded-full overflow-hidden">
              <div class="h-full bg-accent rounded-full transition-[width] duration-300 ease-out" :style="{ width: progressPercent + '%' }"></div>
            </div>
            <span class="text-xs text-text-muted font-mono mt-1 block">{{ progressLabel }}</span>
          </div>

          <!-- Agent phase indicators -->
          <div class="flex gap-1 mb-4 flex-wrap" v-if="isStreaming">
            <div
              v-for="phase in agentPhases"
              :key="phase.key"
              class="flex items-center gap-1 text-[11px] text-text-muted px-2.5 py-1 rounded-full border border-border transition-all duration-200"
              :class="{
                '!border-accent !text-accent bg-accent/8': currentPhase === phase.key,
                '!border-success !text-success bg-success/6': phase.done
              }"
            >
              <span
                class="w-1.5 h-1.5 rounded-full bg-border-dark"
                :class="{
                  '!bg-accent animate-pulse': currentPhase === phase.key,
                  '!bg-success': phase.done
                }"
              ></span>
              {{ phase.label }}
            </div>
          </div>

          <!-- Draft text -->
          <div>
            <pre class="font-serif text-[15px] leading-[1.8] text-text whitespace-pre-wrap break-words m-0">{{ draftText }}<span v-if="isStreaming" class="text-accent font-semibold animate-blink">|</span></pre>
          </div>

          <!-- Controls -->
          <div class="mt-4" v-if="isStreaming">
            <Button variant="destructive" @click="stopStreaming">停止</Button>
          </div>
        </div>

        <!-- Scene detail view -->
        <div v-else-if="selectedScene">
          <div class="flex items-center gap-3 mb-4">
            <h3 class="font-mono text-base">場景 #{{ selectedScene.id.slice(-6) }}</h3>
            <span class="px-1.5 rounded-full text-[10px] font-semibold" :class="statusClass(selectedScene.status)">
              {{ statusLabel(selectedScene.status) }}
            </span>
          </div>

          <div class="mb-5" v-if="sceneDetail?.final_content">
            <h4 class="text-[13px] font-semibold text-secondary-foreground mb-2">最終內容</h4>
            <pre class="font-serif text-[15px] leading-[1.8] text-text whitespace-pre-wrap break-words m-0">{{ sceneDetail.final_content }}</pre>
          </div>

          <div class="mb-5" v-if="sceneDetail?.character_intents?.length">
            <h4 class="text-[13px] font-semibold text-secondary-foreground mb-2">角色意圖</h4>
            <div v-for="ci in sceneDetail.character_intents" :key="ci.id" class="px-3 py-2 bg-surface border border-border rounded-md mb-1.5">
              <strong class="text-[13px] text-accent">{{ ci.character_name }}</strong>
              <p v-if="ci.action_intent" class="text-[13px] text-secondary-foreground mt-1">{{ ci.action_intent }}</p>
            </div>
          </div>

          <!-- Iteration controls -->
          <div class="flex gap-2 mt-5 pt-4 border-t border-border">
            <Button @click="startIteration" :disabled="selectedScene.status === 'COMPLETED'">
              {{ selectedScene.status === 'COMPLETED' ? '已完成' : '迭代改進' }}
            </Button>
            <Button variant="outline" @click="forceComplete" :disabled="selectedScene.status === 'COMPLETED'">
              接受完成
            </Button>
          </div>
        </div>

        <!-- Empty state -->
        <div v-else class="py-10 px-5 text-center text-text-muted flex items-center justify-content h-full">
          <p>選擇左側場景或新建場景開始</p>
        </div>
      </main>

      <!-- Right: Iteration history -->
      <aside class="w-[280px] border-l border-border overflow-y-auto p-4 bg-surface-glass/80" v-if="sceneDetail?.iterations?.length">
        <h3 class="text-[13px] font-semibold mb-3">迭代歷史</h3>
        <div v-for="it in sceneDetail.iterations" :key="it.id" class="px-3 py-2.5 bg-surface border border-border rounded-md mb-2">
          <div class="flex justify-between text-xs font-mono font-semibold mb-1.5">
            <span>第 {{ it.iteration_round }} 輪</span>
            <span v-if="it.alignment_score != null" class="text-accent">{{ it.alignment_score }}/10</span>
          </div>
          <div class="text-xs text-text-muted overflow-hidden text-ellipsis whitespace-nowrap">{{ (it.draft_content || '').slice(0, 100) }}...</div>
          <details v-if="it.self_critique" class="mt-1.5 text-xs">
            <summary class="cursor-pointer text-secondary-foreground text-[11px]">AI 評審</summary>
            <p class="mt-1 text-text-muted text-xs">{{ it.self_critique }}</p>
          </details>
        </div>
      </aside>
    </div>

    <!-- Feedback input for iteration -->
    <div class="flex gap-2 px-6 py-3 border-t border-border bg-surface-glass/80 items-end" v-if="isIterating">
      <textarea
        v-model="humanFeedback"
        rows="2"
        placeholder="輸入修改意見（可選）..."
        class="flex-1 px-3 py-2 border border-border rounded-md text-[13px] bg-surface text-text font-[inherit] resize-none focus:outline-none focus:border-accent"
      ></textarea>
      <Button @click="submitIteration" :disabled="!draftText">
        提交迭代
      </Button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'
import { listScenes, getSceneDetail, startSceneStream, iterateSceneStream } from '../api/core_engine'
import { Button } from '@/components/ui/button'

const store = useProjectStore()
const { projectId } = storeToRefs(store)

// Scene list
const scenes = ref([])
const selectedScene = ref(null)
const sceneDetail = ref(null)
const showNewScene = ref(false)

// New scene form
const newScene = ref({
  base_context: '',
  theme: '',
  tone: '',
  must_include_text: '',
  chaos_level: 0.5,
})

// Streaming state
const isStreaming = ref(false)
const isIterating = ref(false)
const draftText = ref('')
const currentPhase = ref('')
const abortController = ref(null)
const humanFeedback = ref('')
const phaseProgress = ref({ completed: 0, total: 7 })

// Status class helper
function statusClass(status) {
  const map = {
    INIT: 'bg-blue-500/12 text-blue-500',
    RESOLVED: 'bg-accent/12 text-accent',
    WAITING_FOR_REVIEW: 'bg-orange-500/12 text-orange-500',
    COMPLETED: 'bg-success/12 text-success',
  }
  return map[status] || ''
}

// Agent phases for progress indicator
const agentPhases = computed(() => [
  { key: 'init', label: '初始化', done: phaseProgress.value.completed > 0 },
  { key: 'character_intent', label: '角色意圖', done: phaseProgress.value.completed > 1 },
  { key: 'world_resolution', label: '世界解析', done: phaseProgress.value.completed > 2 },
  { key: 'draft', label: '草稿生成', done: phaseProgress.value.completed > 3 },
  { key: 'critique', label: '自我審評', done: phaseProgress.value.completed > 4 },
])

const progressPercent = computed(() => {
  return Math.round((phaseProgress.value.completed / phaseProgress.value.total) * 100)
})

const progressLabel = computed(() => {
  if (!currentPhase.value) return ''
  const labels = {
    init: '初始化場景...',
    character_intent_start: '生成角色意圖...',
    character_intent: '分析角色動機...',
    world_resolution_start: '世界法則解析...',
    world_resolution: '解析世界反應...',
    draft_start: '開始生成草稿...',
    draft_chunk: '生成中...',
    critique_start: 'AI 自我審評...',
    critique_completed: '審評完成',
    complete: '完成',
    error: '發生錯誤',
  }
  return labels[currentPhase.value] || currentPhase.value
})

function statusLabel(status) {
  const map = {
    INIT: '初始化',
    RESOLVED: '已解析',
    WAITING_FOR_REVIEW: '等待審核',
    COMPLETED: '已完成',
  }
  return map[status] || status
}

// Load scenes
async function loadScenes() {
  if (!projectId.value) return
  try {
    scenes.value = await listScenes(projectId.value)
  } catch (e) {
    console.error('[Drafting] 載入場景失敗:', e)
  }
}

// Select a scene
async function selectScene(scene) {
  selectedScene.value = scene
  draftText.value = ''
  isStreaming.value = false
  isIterating.value = false
  try {
    sceneDetail.value = await getSceneDetail(scene.id)
  } catch (e) {
    console.error('[Drafting] 載入場景詳情失敗:', e)
  }
}

// Start drafting a new scene
async function startDrafting() {
  if (!newScene.value.base_context) return

  const mustInclude = newScene.value.must_include_text
    .split('\n')
    .map(s => s.trim())
    .filter(Boolean)

  isStreaming.value = true
  isIterating.value = false
  draftText.value = ''
  phaseProgress.value = { completed: 0, total: 7 }
  showNewScene.value = false

  abortController.value = new AbortController()

  try {
    await startSceneStream({
      project_id: projectId.value,
      base_context: newScene.value.base_context,
      characters: [],
      author_intent: {
        theme: newScene.value.theme,
        tone: newScene.value.tone,
        must_include: mustInclude,
      },
      chaos_level: newScene.value.chaos_level,
    }, handleStreamEvent, (err) => {
      console.error('[Drafting] 串流錯誤:', err)
      isStreaming.value = false
      currentPhase.value = 'error'
    })

    // Reset form
    newScene.value = { base_context: '', theme: '', tone: '', must_include_text: '', chaos_level: 0.5 }
    await loadScenes()
  } catch (e) {
    console.error('[Drafting] 生成失敗:', e)
  } finally {
    isStreaming.value = false
  }
}

// Handle SSE events
function handleStreamEvent(event) {
  currentPhase.value = event.step

  switch (event.step) {
    case 'init':
      phaseProgress.value.completed = 1
      if (event.scene_id) {
        selectedScene.value = { id: event.scene_id, status: 'INIT' }
      }
      break

    case 'character_intent_start':
      phaseProgress.value.completed = 2
      break

    case 'character_intent':
      break

    case 'world_resolution_start':
      phaseProgress.value.completed = 3
      break

    case 'world_resolution':
      phaseProgress.value.completed = 4
      break

    case 'draft_start':
      phaseProgress.value.completed = 5
      break

    case 'draft_chunk':
      if (event.content) {
        draftText.value += event.content
      }
      break

    case 'critique_start':
      phaseProgress.value.completed = 6
      break

    case 'critique_completed':
      phaseProgress.value.completed = 7
      if (selectedScene.value) {
        selectedScene.value.status = 'WAITING_FOR_REVIEW'
      }
      if (event.scene_id) {
        loadSceneDetail(event.scene_id)
      }
      break

    case 'complete':
      phaseProgress.value.completed = 7
      if (selectedScene.value) {
        selectedScene.value.status = 'COMPLETED'
      }
      if (event.scene_id) {
        loadSceneDetail(event.scene_id)
      }
      break

    case 'error':
      console.error('[Drafting] 後端錯誤:', event.message)
      break
  }
}

// Load scene detail after streaming completes
async function loadSceneDetail(sceneId) {
  try {
    sceneDetail.value = await getSceneDetail(sceneId)
  } catch (e) {
    console.error('[Drafting] 載入場景詳情失敗:', e)
  }
}

// Start iteration on existing scene
function startIteration() {
  if (!selectedScene.value) return
  isIterating.value = true
  draftText.value = ''
  humanFeedback.value = ''
}

// Submit iteration
async function submitIteration() {
  if (!selectedScene.value) return

  isStreaming.value = true
  isIterating.value = false
  draftText.value = ''
  phaseProgress.value = { completed: 0, total: 3 }

  try {
    await iterateSceneStream({
      scene_id: selectedScene.value.id,
      human_feedback: humanFeedback.value,
    }, handleStreamEvent, (err) => {
      console.error('[Drafting] 迭代串流錯誤:', err)
      isStreaming.value = false
    })
    await loadScenes()
  } catch (e) {
    console.error('[Drafting] 迭代失敗:', e)
  } finally {
    isStreaming.value = false
  }
}

// Force complete
async function forceComplete() {
  if (!selectedScene.value) return

  isStreaming.value = true
  phaseProgress.value = { completed: 0, total: 1 }

  try {
    await iterateSceneStream({
      scene_id: selectedScene.value.id,
      force_complete: true,
    }, (event) => {
      if (event.step === 'complete') {
        selectedScene.value.status = 'COMPLETED'
        loadSceneDetail(selectedScene.value.id)
      }
    }, (err) => {
      console.error('[Drafting] 完成錯誤:', err)
    })
    await loadScenes()
  } catch (e) {
    console.error('[Drafting] 強制完成失敗:', e)
  } finally {
    isStreaming.value = false
  }
}

// Stop streaming
function stopStreaming() {
  if (abortController.value) {
    abortController.value.abort()
  }
  isStreaming.value = false
}

onMounted(() => {
  loadScenes()
})

onUnmounted(() => {
  stopStreaming()
})
</script>

<style scoped>
@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}
.animate-blink {
  animation: blink 0.8s infinite;
}
</style>
