<template>
  <div class="grid grid-cols-[220px_1fr] gap-6 max-w-[1100px] min-h-[calc(100vh-220px)]">
    <!-- Character List -->
    <div>
      <h3 class="font-display text-lg mb-3">角色列表</h3>

      <!-- Loading State with progress -->
      <div v-if="loading" class="text-center py-8 text-muted-foreground" role="status" aria-live="polite">
        <Loader2 :size="24" class="mb-2 animate-spin" />
        <p class="text-[13px] mb-2">正在生成角色人設...</p>
        <div v-if="genProgress" class="h-1 bg-surface-alt rounded-sm overflow-hidden mt-2">
          <div class="h-full bg-accent rounded-sm transition-[width] duration-500 ease-out" :style="{ width: genProgress + '%' }"></div>
        </div>
        <p v-if="genProgress" class="text-[11px] text-muted-foreground mt-1">
          {{ genProgress }}% 完成
        </p>
      </div>

      <!-- Character Items -->
      <template v-else>
        <div v-for="(c, i) in profiles" :key="i"
          class="py-2 px-2.5 rounded-md cursor-pointer flex items-center gap-2 transition-all duration-180 mb-1"
          :class="selectedIdx === i ? 'bg-[rgba(201,169,89,0.1)] border-l-[3px] border-l-accent' : 'hover:bg-surface-alt'"
          @click="selectedIdx = i"
        >
          <span class="w-7 h-7 rounded-full text-white flex items-center justify-center text-xs font-semibold shrink-0"
            :style="{ background: avatarColor(i) }">{{ (c.name || '?')[0] }}</span>
          <div>
            <div class="text-[13px] font-medium">{{ c.name }}</div>
            <Badge variant="muted" class="text-[9px]">{{ c.role_in_story || c.archetype || '' }}</Badge>
          </div>
        </div>

        <!-- Generate Button -->
        <Button variant="outline" size="sm" class="mt-3 w-full" @click="handleGenerate">
          {{ profiles.length ? '重新生成角色人設' : '+ 生成角色人設' }}
        </Button>
      </template>
    </div>

    <!-- Empty State (no characters, not loading) -->
    <div v-if="!loading && !profiles.length" class="text-center py-20">
      <User :size="48" class="text-muted-foreground mb-4" />
      <h3 class="font-display text-xl mb-2">尚未生成角色人設</h3>
      <p class="text-sm text-secondary-foreground mb-5">點擊左側「生成角色人設」按鈕，基於知識圖譜生成深度角色檔案。</p>
    </div>

    <!-- Loading State (Editor Area) -->
    <div v-if="loading" class="flex items-center justify-center">
      <div class="text-center text-muted-foreground">
        <Loader2 :size="32" class="mb-3 animate-spin" />
        <p class="text-sm">正在生成角色人設，請稍候...</p>
      </div>
    </div>

    <!-- Character Editor -->
    <div v-if="!loading && current">
      <!-- Header Row -->
      <div class="flex items-start gap-4 mb-5">
        <span class="w-12 h-12 rounded-full text-white flex items-center justify-center text-xl font-semibold"
          :style="{ background: avatarColor(selectedIdx) }">{{ (current.name || '?')[0] }}</span>
        <div class="flex-1">
          <div class="flex items-center gap-2">
            <h2 class="font-display text-[28px] m-0">{{ current.name }}</h2>
            <Button variant="ghost" size="sm" @click="showModal = true" title="查看完整檔案" aria-label="查看完整檔案"><ClipboardList :size="14" /></Button>
          </div>
          <div class="flex gap-1.5 flex-wrap mt-1">
            <Badge variant="accent">{{ current.role_in_story || '未定義' }}</Badge>
            <Badge v-if="current.archetype" variant="muted">{{ current.archetype }}</Badge>
            <Badge v-if="current.age" variant="muted">{{ current.age }}歲</Badge>
            <Badge v-if="current.gender" variant="muted">{{ current.gender }}</Badge>
            <Badge v-if="current.mbti" variant="muted">{{ current.mbti }}</Badge>
          </div>
        </div>
      </div>

      <!-- Identity / Backstory -->
      <div v-if="current.identity" class="mb-4">
        <h4 class="text-sm font-semibold mb-2">身份認同</h4>
        <Card class="text-[13px] leading-relaxed text-secondary-foreground">{{ current.identity }}</Card>
      </div>

      <div v-if="current.backstory" class="mb-4">
        <h4 class="text-sm font-semibold mb-2">背景故事</h4>
        <Card class="text-[13px] leading-relaxed text-secondary-foreground">{{ current.backstory }}</Card>
      </div>

      <!-- Memory Imprints -->
      <div v-if="current.memory_imprints && current.memory_imprints.length" class="mb-4">
        <h4 class="text-sm font-semibold mb-2">記憶印記</h4>
        <div class="flex gap-2 flex-wrap">
          <Card v-for="(mem, mi) in current.memory_imprints" :key="mi" class="px-3 py-2 flex-1 min-w-[200px]">
            <span class="text-[11px] text-accent font-semibold">記憶 {{ mi + 1 }}</span>
            <p class="text-xs text-secondary-foreground mt-1 leading-relaxed m-0">{{ mem }}</p>
          </Card>
        </div>
      </div>

      <div class="grid grid-cols-2 gap-5">
        <!-- Left: Traits & Core Drives -->
        <div>
          <h4 class="text-sm font-semibold mb-2">性格特質</h4>
          <div v-if="current.traits && current.traits.length" class="flex gap-1.5 flex-wrap mb-5">
            <Badge v-for="t in current.traits" :key="t" variant="accent">{{ t }}</Badge>
          </div>
          <div v-else class="mb-5 text-muted-foreground text-[13px]">暫無性格特質</div>

          <h4 class="text-sm font-semibold mb-2">核心驅動</h4>
          <Card class="mb-2"><span class="font-mono text-[11px]">wish:</span> {{ current.core_desire }}</Card>
          <Card class="mb-2"><span class="font-mono text-[11px]">fear:</span> {{ current.core_fear }}</Card>
          <Card class="mb-2"><span class="font-mono text-[11px]">flaw:</span> {{ current.core_flaw }}</Card>
          <Card v-if="current.emotional_baseline"><span class="font-mono text-[11px]">stress:</span> {{ current.emotional_baseline }}</Card>
          <Card v-if="current.speech_pattern" class="mt-2"><span class="font-mono text-[11px]">speech:</span> {{ current.speech_pattern }}</Card>

          <!-- Behavioral Pattern -->
          <div v-if="current.behavioral_pattern" class="mt-4">
            <h4 class="text-sm font-semibold mb-2">行為模式</h4>
            <Card class="text-[13px] leading-relaxed text-secondary-foreground">{{ current.behavioral_pattern }}</Card>
          </div>

          <!-- Influence metrics -->
          <div v-if="current.influence != null || current.emotional_tendency" class="mt-4">
            <h4 class="text-sm font-semibold mb-2">影響力指標</h4>
            <Card v-if="current.influence != null" class="flex items-center gap-3 mb-2">
              <span class="text-xs text-muted-foreground w-[60px]">影響力</span>
              <div class="flex-1 h-1.5 bg-surface-alt rounded-sm">
                <div class="h-full rounded-sm transition-[width] duration-300 ease-out" :style="{ width: (current.influence * 100) + '%', background: influenceColor(current.influence) }"></div>
              </div>
              <span class="font-mono text-xs">{{ Math.round(current.influence * 100) }}%</span>
            </Card>
            <Card v-if="current.emotional_tendency" class="text-[13px] leading-relaxed text-secondary-foreground">
              <span class="font-mono text-[11px]">情感傾向:</span> {{ current.emotional_tendency }}
            </Card>
          </div>
        </div>

        <!-- Right: Relations -->
        <div>
          <h4 class="text-sm font-semibold mb-2">角色關係</h4>
          <div v-if="current.relationships && current.relationships.length">
            <Card v-for="r in current.relationships" :key="r.target + r.type" class="flex items-center gap-3 p-3 mb-2">
              <span class="w-8 h-8 rounded-full bg-surface-alt flex items-center justify-center text-sm font-semibold">{{ r.target[0] }}</span>
              <div class="flex-1">
                <div class="text-sm font-medium">{{ r.target }}</div>
                <Badge variant="muted" class="text-[10px]">{{ r.type }}</Badge>
              </div>
              <div class="w-20">
                <div class="text-[10px] text-muted-foreground mb-0.5">信任 {{ Math.round((r.trust_level || 0) * 100) }}%</div>
                <div class="h-1 bg-surface-alt rounded-sm">
                  <div class="h-full rounded-sm transition-[width] duration-300 ease-out" :style="{ width: Math.round((r.trust_level || 0) * 100) + '%', background: trustColor(r.trust_level) }"></div>
                </div>
              </div>
            </Card>
          </div>
          <div v-else class="mb-5 text-muted-foreground text-[13px]">暫無角色關係</div>

          <!-- Beliefs -->
          <div v-if="current.beliefs && current.beliefs.length" class="mt-4">
            <h4 class="text-sm font-semibold mb-2">信念體系</h4>
            <Card v-for="b in current.beliefs" :key="b" class="px-3 py-2 mb-1.5 text-[13px] text-secondary-foreground">
              {{ b }}
            </Card>
          </div>
        </div>
      </div>

      <div class="mt-5 text-right">
        <Button @click="$router.push({ name: 'simulation' })">開始敘事模擬 &rarr;</Button>
      </div>
    </div>

    <!-- Profile Detail Modal -->
    <Teleport to="body">
      <Transition name="modal">
        <div v-if="showModal && current" class="fixed inset-0 bg-[rgba(26,26,46,0.4)] flex items-center justify-center z-[100] backdrop-blur-[4px]" @click.self="showModal = false">
          <div class="bg-surface rounded-2xl p-6 w-[90%] max-w-[640px] shadow-[0_20px_60px_rgba(0,0,0,0.15)]">
            <div class="flex justify-between items-center mb-4">
              <div class="flex items-center gap-3">
                <span class="w-12 h-12 rounded-full text-white flex items-center justify-center text-xl font-semibold"
                  :style="{ background: avatarColor(selectedIdx) }">{{ (current.name || '?')[0] }}</span>
                <div>
                  <h3 class="font-display text-[22px] m-0">{{ current.name }}</h3>
                  <div class="flex gap-1 flex-wrap mt-0.5">
                    <Badge variant="accent">{{ current.role_in_story || '' }}</Badge>
                    <Badge v-if="current.archetype" variant="muted">{{ current.archetype }}</Badge>
                  </div>
                </div>
              </div>
              <Button variant="ghost" size="sm" @click="showModal = false" aria-label="關閉"><X :size="14" /></Button>
            </div>

            <!-- Full profile in modal -->
            <div class="max-h-[60vh] overflow-y-auto">
              <!-- Basic Info Grid -->
              <div class="grid grid-cols-3 gap-2 mb-4">
                <div v-if="current.age" class="p-2 bg-surface-alt rounded-md text-center">
                  <span class="block text-[10px] text-muted-foreground mb-0.5">年齡</span>
                  <span class="block text-[13px] font-medium text-foreground">{{ current.age }}</span>
                </div>
                <div v-if="current.gender" class="p-2 bg-surface-alt rounded-md text-center">
                  <span class="block text-[10px] text-muted-foreground mb-0.5">性別</span>
                  <span class="block text-[13px] font-medium text-foreground">{{ current.gender }}</span>
                </div>
                <div v-if="current.mbti" class="p-2 bg-surface-alt rounded-md text-center">
                  <span class="block text-[10px] text-muted-foreground mb-0.5">MBTI</span>
                  <span class="block text-[13px] font-medium text-foreground">{{ current.mbti }}</span>
                </div>
                <div v-if="current.occupation" class="p-2 bg-surface-alt rounded-md text-center">
                  <span class="block text-[10px] text-muted-foreground mb-0.5">職業</span>
                  <span class="block text-[13px] font-medium text-foreground">{{ current.occupation }}</span>
                </div>
                <div v-if="current.status" class="p-2 bg-surface-alt rounded-md text-center">
                  <span class="block text-[10px] text-muted-foreground mb-0.5">狀態</span>
                  <span class="block text-[13px] font-medium text-foreground">{{ current.status }}</span>
                </div>
                <div v-if="current.faction_id" class="p-2 bg-surface-alt rounded-md text-center">
                  <span class="block text-[10px] text-muted-foreground mb-0.5">陣營</span>
                  <span class="block text-[13px] font-medium text-foreground">{{ current.faction_id }}</span>
                </div>
              </div>

              <!-- Identity -->
              <div v-if="current.identity" class="mb-3">
                <div class="text-xs font-semibold text-muted-foreground mb-1">身份認同</div>
                <p class="text-[13px] text-secondary-foreground leading-relaxed m-0">{{ current.identity }}</p>
              </div>

              <!-- Backstory -->
              <div v-if="current.backstory" class="mb-3">
                <div class="text-xs font-semibold text-muted-foreground mb-1">背景故事</div>
                <p class="text-[13px] text-secondary-foreground leading-relaxed m-0">{{ current.backstory }}</p>
              </div>

              <!-- Memory Imprints -->
              <div v-if="current.memory_imprints && current.memory_imprints.length" class="mb-3">
                <div class="text-xs font-semibold text-muted-foreground mb-1.5">記憶印記</div>
                <div v-for="(mem, mi) in current.memory_imprints" :key="mi"
                  class="px-2.5 py-1.5 bg-surface-alt rounded-md mb-1 text-xs text-secondary-foreground">
                  {{ mem }}
                </div>
              </div>

              <!-- Traits -->
              <div v-if="current.traits && current.traits.length" class="mb-3">
                <div class="text-xs font-semibold text-muted-foreground mb-1.5">性格特質</div>
                <div class="flex gap-1 flex-wrap">
                  <Badge v-for="t in current.traits" :key="t" variant="accent">{{ t }}</Badge>
                </div>
              </div>

              <!-- Core drives -->
              <div class="mb-3">
                <div class="text-xs font-semibold text-muted-foreground mb-1.5">核心驅動</div>
                <div class="grid grid-cols-3 gap-1.5">
                  <div class="text-center p-2 bg-[rgba(34,197,94,0.06)] rounded-md">
                    <div class="text-[10px] text-success font-semibold">願望</div>
                    <div class="text-[11px] text-secondary-foreground">{{ current.core_desire || '—' }}</div>
                  </div>
                  <div class="text-center p-2 bg-[rgba(239,68,68,0.06)] rounded-md">
                    <div class="text-[10px] text-error font-semibold">恐懼</div>
                    <div class="text-[11px] text-secondary-foreground">{{ current.core_fear || '—' }}</div>
                  </div>
                  <div class="text-center p-2 bg-[rgba(201,169,89,0.06)] rounded-md">
                    <div class="text-[10px] text-accent font-semibold">缺陷</div>
                    <div class="text-[11px] text-secondary-foreground">{{ current.core_flaw || '—' }}</div>
                  </div>
                </div>
              </div>

              <!-- Beliefs -->
              <div v-if="current.beliefs && current.beliefs.length">
                <div class="text-xs font-semibold text-muted-foreground mb-1.5">信念體系</div>
                <ul class="m-0 pl-4 text-xs text-secondary-foreground">
                  <li v-for="b in current.beliefs" :key="b" class="mb-0.5">{{ b }}</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'
import { generateCharacters, getCharacterProfiles } from '../api/character'
import { getTaskStatus } from '../api/task'
import { User, Loader2, ClipboardList, X } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const router = useRouter()
const route = useRoute()
const store = useProjectStore()
const { projectData, profiles } = storeToRefs(store)

const selectedIdx = ref(0)
const loading = ref(false)
const genProgress = ref(0)
const showModal = ref(false)

let pollTimer = null

const current = computed(() => profiles.value[selectedIdx.value] || null)

const AVATAR_COLORS = ['#C9A959', '#59A9C9', '#9382BA', '#6B9B7A', '#C95959', '#59C9A9']
const avatarColor = (i) => AVATAR_COLORS[i % AVATAR_COLORS.length]

const influenceColor = (val) => {
  if (val > 0.7) return 'var(--success)'
  if (val > 0.4) return 'var(--warning)'
  return 'var(--error)'
}

const trustColor = (val) => {
  if (val > 0.7) return 'var(--success)'
  if (val > 0.4) return 'var(--warning)'
  return 'var(--error)'
}

const loadCharacters = async () => {
  const graphId = projectData.value?.graph_id
  const pId = route.params.projectId || projectData.value?.project_id
  if (!graphId && !pId) return

  // Always try to fetch full profiles from character API.
  // getProject may populate profiles with minimal data (name/identity/status only),
  // so we overwrite with the complete version when available.
  if (!loading.value) {
    try {
      const res = await getCharacterProfiles(graphId || 'none', pId)
      if (res.success && res.data?.profiles?.length) {
        store.setProfiles(res.data.profiles)
      }
    } catch (e) {
      console.warn('Failed to load character profiles:', e)
    }
  }
}

const handleGenerate = async () => {
  if (!projectData.value?.graph_id) return
  loading.value = true
  genProgress.value = 0
  selectedIdx.value = 0
  try {
    const res = await generateCharacters({
      graph_id: projectData.value.graph_id,
      project_id: projectData.value.project_id,
      world_context: projectData.value.desc || ''
    })

    // Check for async task
    if (res.data?.task_id || res.task_id) {
      startProgressPolling(res.data?.task_id || res.task_id)
      return
    }

    if (res.data?.profiles || res.profiles) {
      store.setProfiles(res.data?.profiles || res.profiles)
    }
  } catch (err) {
    console.error('Failed to generate characters:', err)
  } finally {
    if (!pollTimer) loading.value = false
  }
}

// Progress polling for async generation
const startProgressPolling = (taskId) => {
  genProgress.value = 10
  pollTimer = setInterval(async () => {
    try {
      const status = await getTaskStatus(taskId)
      if (status.success && status.data) {
        const pct = status.data.progress || status.data.percent
        if (pct != null) genProgress.value = Math.min(95, pct)

        if (status.data.status === 'completed' || status.data.completed) {
          stopProgressPolling()
          genProgress.value = 100
          if (status.data.result?.profiles) {
            store.setProfiles(status.data.result.profiles)
          }
          loading.value = false
        } else if (status.data.status === 'failed') {
          stopProgressPolling()
          loading.value = false
        }
      }
    } catch {
      stopProgressPolling()
      loading.value = false
    }
  }, 2000)
}

const stopProgressPolling = () => {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
}

watch(
  () => projectData.value?.graph_id || projectData.value?.project_id,
  (newVal) => {
    if (newVal) loadCharacters()
  },
  { immediate: true }
)

onUnmounted(stopProgressPolling)
</script>

<style scoped>
/* Vue transition for modal */
.modal-enter-active,
.modal-leave-active { transition: opacity 0.3s ease; }
.modal-enter-from,
.modal-leave-to { opacity: 0; }
</style>
