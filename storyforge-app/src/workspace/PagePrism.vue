<template>
  <div class="flex flex-col h-full overflow-hidden">
    <div class="px-6 pt-5 pb-3 border-b border-border">
      <h2 class="font-display text-xl text-foreground mb-1">意識稜鏡</h2>
      <p class="text-[13px] text-muted-foreground">多視角敘事投影 — 初瀾 / 折映 / 溺夢 / 通透</p>
    </div>

    <div class="flex flex-1 overflow-hidden">
      <!-- Left: Config + Input -->
      <aside class="w-[280px] border-r border-border overflow-y-auto bg-surface-glass/80">
        <div class="p-4 border-b border-border" v-if="!sessionStarted">
          <h3 class="text-[13px] font-semibold mb-3">初始化</h3>
          <label class="block text-xs font-medium text-secondary-foreground mb-2.5">
            意識主體名稱
            <input v-model="config.consciousness_name" placeholder="角色名稱" class="block w-full mt-1 px-2.5 py-1.5 border border-border rounded-md text-[13px] bg-surface text-foreground font-inherit focus:outline-none focus:border-accent" />
          </label>
          <label class="block text-xs font-medium text-secondary-foreground mb-2.5">
            意識描述
            <textarea v-model="config.consciousness_desc" rows="3" placeholder="描述意識特質、記憶偏好..." class="block w-full mt-1 px-2.5 py-1.5 border border-border rounded-md text-[13px] bg-surface text-foreground font-inherit resize-y focus:outline-none focus:border-accent"></textarea>
          </label>
          <label class="block text-xs font-medium text-secondary-foreground mb-2.5">
            世界背景
            <textarea v-model="config.world_context" rows="2" placeholder="當前世界的情境背景" class="block w-full mt-1 px-2.5 py-1.5 border border-border rounded-md text-[13px] bg-surface text-foreground font-inherit resize-y focus:outline-none focus:border-accent"></textarea>
          </label>
          <label class="block text-xs font-medium text-secondary-foreground mb-2.5">
            故事前提
            <input v-model="config.story_premise" placeholder="故事的核心衝突" class="block w-full mt-1 px-2.5 py-1.5 border border-border rounded-md text-[13px] bg-surface text-foreground font-inherit focus:outline-none focus:border-accent" />
          </label>
          <label class="block text-xs font-medium text-secondary-foreground mb-2.5">
            宿主角色（每行一個名稱）
            <textarea v-model="config.hosts_text" rows="2" placeholder="例如：林曉月&#10;陳默" class="block w-full mt-1 px-2.5 py-1.5 border border-border rounded-md text-[13px] bg-surface text-foreground font-inherit resize-y focus:outline-none focus:border-accent"></textarea>
          </label>
          <button
            class="w-full px-4 py-2 bg-accent text-white border-none rounded-md text-[13px] font-medium cursor-pointer hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed"
            @click="initPrism"
            :disabled="initializing"
          >
            {{ initializing ? '初始化中...' : '開始稜鏡投影' }}
          </button>
        </div>

        <!-- Stepping controls -->
        <div class="p-4 border-b border-border" v-else>
          <h3 class="text-[13px] font-semibold mb-3">投影控制</h3>
          <div class="text-[11px] text-muted-foreground mb-2">
            <span class="font-mono">Session: {{ sessionId?.slice(-8) }}</span>
          </div>
          <div class="flex items-center gap-2 mb-3">
            <span class="text-xs text-secondary-foreground whitespace-nowrap">透明度</span>
            <div class="flex-1 h-1.5 bg-border rounded-[3px] overflow-hidden">
              <div class="h-full bg-gradient-to-r from-accent to-white rounded-[3px] transition-[width] duration-500 ease-out" :style="{ width: (sessionStatus?.lucidity || 0) * 100 + '%' }"></div>
            </div>
            <span class="text-xs font-mono text-accent min-w-[36px] text-right">{{ Math.round((sessionStatus?.lucidity || 0) * 100) }}%</span>
          </div>
          <button
            class="w-full px-4 py-2 bg-accent text-white border-none rounded-md text-[13px] font-medium cursor-pointer hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed"
            @click="stepPrism"
            :disabled="stepping || sessionStatus?.is_completed"
          >
            {{ stepping ? '投影中...' : (sessionStatus?.is_completed ? '已完成' : '執行下一步') }}
          </button>
        </div>

        <!-- Spectrum display -->
        <div class="p-4 border-b border-border" v-if="spectrum && Object.keys(spectrum).length">
          <h3 class="text-[13px] font-semibold mb-3">頻譜</h3>
          <div class="flex flex-col gap-1.5">
            <div v-for="(value, axis) in spectrum" :key="axis" class="flex items-center gap-2">
              <span class="text-[11px] font-mono text-secondary-foreground w-20 text-right">{{ axis }}</span>
              <div class="flex-1 h-1 bg-border rounded-[2px] overflow-hidden">
                <div class="h-full bg-accent rounded-[2px] transition-[width] duration-400 ease-out" :style="{ width: value * 100 + '%' }"></div>
              </div>
              <span class="text-[11px] font-mono text-muted-foreground min-w-[32px]">{{ (value * 100).toFixed(0) }}%</span>
            </div>
          </div>
        </div>

        <!-- History -->
        <div class="p-4 border-b border-border" v-if="history.length">
          <h3 class="text-[13px] font-semibold mb-3">投影歷史 ({{ history.length }})</h3>
          <div class="flex flex-col gap-1 max-h-[200px] overflow-y-auto">
            <div
              v-for="(entry, i) in history"
              :key="i"
              class="flex gap-2 items-center px-2 py-1.5 rounded-md cursor-pointer text-xs transition-colors duration-150 hover:bg-surface"
              :class="{ 'bg-[#C9A959]/[0.08]': selectedHistory === i }"
              @click="selectedHistory = i"
            >
              <span
                class="text-[10px] px-1.5 py-[2px] rounded-full font-semibold"
                :class="{
                  'bg-[#87CEFA]/15 text-[#5ba8d4]': entry.layer === 0,
                  'bg-[#C9A959]/15 text-accent': entry.layer === 1,
                  'bg-[#9370db]/15 text-[#9370db]': entry.layer === 2,
                  'bg-white/[0.12] text-foreground': entry.layer === 3
                }"
              >{{ entry.layer_name }}</span>
              <span class="font-mono text-muted-foreground">{{ entry.refraction_axis }}</span>
            </div>
          </div>
        </div>
      </aside>

      <!-- Center: Prism Visualization -->
      <main class="flex-1 overflow-y-auto px-6 py-5">
        <!-- 4-layer visualization -->
        <div class="flex flex-col gap-3" v-if="sessionStarted">
          <div
            v-for="(layer, idx) in layers"
            :key="idx"
            class="p-4 border border-border rounded-md transition-all duration-300"
            :class="[
              {
                'border-l-[4px] border-l-[#5ba8d4]': idx === 0,
                'border-l-[4px] border-l-accent': idx === 1,
                'border-l-[4px] border-l-[#9370db]': idx === 2,
                'border-l-[4px] border-l-foreground': idx === 3,
                'shadow-[0_0_12px_rgba(201,169,89,0.15)]': sessionStatus?.current_layer === idx,
                'opacity-70': sessionStatus?.current_layer > idx
              }
            ]"
          >
            <div class="flex justify-between items-center mb-2">
              <span class="text-[15px] font-semibold font-display">{{ layer.name }}</span>
              <span class="text-xs text-muted-foreground">{{ layer.desc }}</span>
            </div>
            <div class="mt-2" v-if="currentNarrative && selectedHistoryEntry?.layer === idx">
              <pre class="font-serif text-sm leading-loose text-foreground whitespace-pre-wrap break-words m-0">{{ selectedHistoryEntry.narrative }}</pre>
            </div>
            <div class="mt-2" v-else-if="layer.frag">
              <pre class="font-serif text-[13px] leading-loose text-secondary-foreground whitespace-pre-wrap break-words m-0 max-h-[120px] overflow-hidden">{{ layer.frag }}</pre>
            </div>
            <div v-else class="text-[13px] text-muted-foreground text-center py-2">
              {{ sessionStatus?.current_layer > idx ? '已完成' : (sessionStatus?.current_layer === idx ? '投影中...' : '待解鎖') }}
            </div>
          </div>
        </div>

        <p v-if="errorMessage" role="alert" class="p-3 text-red-500">{{ errorMessage }}</p>
        <div v-if="selectedHistoryEntry?.causal_nodes?.length" class="mt-4 text-xs break-all">
          因果節點（可複製至圖譜查詢）
          <div v-for="id in selectedHistoryEntry.causal_nodes" :key="id">{{ id }}</div>
        </div>

        <!-- Current narrative display during stepping -->
        <div v-if="currentNarrative && stepping" class="mt-4">
          <h4 class="text-[13px] text-accent mb-2">正在投影...</h4>
          <pre class="font-serif text-sm leading-loose text-foreground whitespace-pre-wrap break-words m-0">{{ currentNarrative }}</pre>
        </div>

        <!-- Empty state -->
        <div v-if="!sessionStarted" class="p-10 text-center text-muted-foreground flex flex-col items-center justify-center h-full">
          <p>配置左側參數後開始意識稜鏡投影</p>
          <p class="text-xs mt-2 opacity-70">四層稜鏡將逐層解析角色的意識深度</p>
        </div>
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'

const BASE_URL = (typeof window !== 'undefined' && window.__TAURI__)
  ? 'http://127.0.0.1:5001'
  : (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001')

const store = useProjectStore()
const { projectId } = storeToRefs(store)

// Config
const config = ref({
  consciousness_name: '',
  consciousness_desc: '',
  world_context: '',
  story_premise: '',
  hosts_text: '',
})

// State
const errorMessage = ref('')
const sessionKey = computed(() => 'storyforge:prism:' + projectId.value)
const initializing = ref(false)
const stepping = ref(false)
const sessionStarted = ref(false)
const sessionId = ref(null)
const sessionStatus = ref(null)
const currentNarrative = ref('')
const history = ref([])
const selectedHistory = ref(-1)
const spectrum = ref({})

const selectedHistoryEntry = computed(() => {
  if (selectedHistory.value >= 0 && selectedHistory.value < history.value.length) {
    return history.value[selectedHistory.value]
  }
  return null
})

const layerNames = ['初瀾', '折映', '溺夢', '通透']
const layerDescs = ['角色表層反應', '內在矛盾折射', '潛意識投射', '超越性洞察']

const layers = computed(() => {
  return layerNames.map((name, idx) => {
    const histForLayer = history.value.filter(h => h.layer === idx)
    const lastFrag = histForLayer.length > 0 ? histForLayer[histForLayer.length - 1] : null
    return {
      name,
      desc: layerDescs[idx],
      frag: lastFrag?.fragment?.memory || lastFrag?.narrative?.slice(0, 300) || null,
    }
  })
})

async function initPrism() {
  if (!config.value.consciousness_name) return

  errorMessage.value = ''
  initializing.value = true
  const hosts = config.value.hosts_text.split('\n').map(s => s.trim()).filter(Boolean)
  const hostProfiles = hosts.map(name => ({ name, description: '' }))

  try {
    const res = await fetch(`${BASE_URL}/api/consciousness/init`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        consciousness_profile: {
          name: config.value.consciousness_name,
          description: config.value.consciousness_desc,
        },
        host_profiles: hostProfiles,
        world_context: config.value.world_context,
        story_premise: config.value.story_premise,
        project_id: projectId.value || '',
      }),
    })
    const json = await res.json()
    if (json.success) {
      sessionId.value = json.data.session_id
      sessionStorage.setItem(sessionKey.value, sessionId.value)
      sessionStarted.value = true
      await refreshStatus()
    } else {
      errorMessage.value = json.error
    }
  } catch (e) {
    errorMessage.value = e.message
  } finally {
    initializing.value = false
  }
}

async function stepPrism() {
  if (!sessionId.value) return
  errorMessage.value = ''
  stepping.value = true
  try {
    const res = await fetch(`${BASE_URL}/api/consciousness/step`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId.value, project_id: projectId.value }),
    })
    const json = await res.json()
    if (!json.success) throw new Error(json.error)
    await refreshStatus()
  } catch (e) {
    errorMessage.value = e.message
  } finally {
    stepping.value = false
  }
}

async function refreshStatus() {
  const sid = sessionId.value
  if (!sid) return
  try {
    const res = await fetch(`${BASE_URL}/api/consciousness/session/${sid}?project_id=${encodeURIComponent(projectId.value)}`)
    const json = await res.json()
    if (sid !== sessionId.value) return
    if (res.status === 404) {
      sessionStorage.removeItem(sessionKey.value)
      sessionStarted.value = false
      return
    }
    if (!json.success) throw new Error(json.error)
    sessionStarted.value = true
    sessionStatus.value = json.data
    spectrum.value = json.data.spectrum || {}
    history.value = json.data.history || []
    selectedHistory.value = history.value.length - 1
    currentNarrative.value = selectedHistoryEntry.value?.narrative || ''
  } catch (e) {
    errorMessage.value = e.message
  }
}

watch(projectId, id => {
  history.value = []
  spectrum.value = {}
  sessionStatus.value = null
  sessionStarted.value = false
  sessionId.value = id && sessionStorage.getItem(sessionKey.value)
  refreshStatus()
}, { immediate: true })
</script>
