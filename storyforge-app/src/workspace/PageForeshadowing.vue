<template>
  <div class="max-w-[1200px]">
    <div class="flex justify-between items-center mb-5">
      <h2 class="font-display text-[28px]">伏筆追蹤</h2>
      <div class="flex gap-2 items-center">
        <span
          v-if="density.status"
          class="text-[11px] px-2.5 py-[3px] rounded-[10px] font-semibold"
          :class="{
            'bg-green-500/10 text-green-500': density.status === 'ok',
            'bg-red-500/10 text-red-500': density.status === 'too_dense',
            'bg-[#C9A959]/10 text-[#C9A959]': density.status === 'too_sparse'
          }"
        >
          {{ densityLabel }}
        </span>
        <Button size="sm" @click="showCreate = true">+ 新增伏筆</Button>
      </div>
    </div>

    <div v-if="loading" class="text-center p-12 text-muted-foreground">載入中...</div>

    <div v-else-if="!total" class="bg-surface rounded-xl border border-border p-12 text-center">
      <p class="text-muted-foreground">暫無伏筆。點擊「+ 新增伏筆」開始追蹤。</p>
    </div>

    <div v-else class="grid grid-cols-4 gap-4">
      <div v-for="state in states" :key="state.key" class="min-h-[200px]">
        <div class="flex items-center gap-2 py-2 mb-2 border-b-2 border-border">
          <span class="w-2.5 h-2.5 rounded-full" :style="{background: state.color}"></span>
          <span class="text-[13px] font-semibold flex-1">{{ state.label }}</span>
          <span class="text-[11px] font-mono text-muted-foreground bg-surface-alt px-1.5 py-[1px] rounded-lg">{{ (grouped[state.key] || []).length }}</span>
        </div>
        <div class="flex flex-col gap-2">
          <div
            v-for="f in (grouped[state.key] || [])"
            :key="f.id"
            class="bg-surface rounded-xl border border-border p-2.5 px-3 cursor-pointer transition-transform duration-150 hover:-translate-y-px hover:shadow-[0_2px_8px_rgba(0,0,0,0.06)]"
            @click="selectCard(f)"
          >
            <div
              class="inline-block text-[10px] font-semibold px-1.5 py-[1px] rounded mb-1.5"
              :class="{
                'bg-red-500/10 text-red-500': f.priority === 'major',
                'bg-[#C9A959]/10 text-[#C9A959]': f.priority === 'minor',
                'bg-black/[0.04] text-[#999]': f.priority === 'background'
              }"
            >{{ priorityLabel(f.priority) }}</div>
            <p class="text-[13px] text-foreground m-0 mb-1.5 leading-normal">{{ f.description }}</p>
            <div v-if="f.trigger_condition" class="text-[11px] text-muted-foreground mb-1">觸發：{{ f.trigger_condition }}</div>
            <div v-if="f.deadline_chapter" class="text-[11px] text-muted-foreground mb-1">截止章節：{{ f.deadline_chapter }}</div>
            <div v-if="canAdvance(state.key)" class="mt-2">
              <Button variant="outline" size="sm" @click.stop="advance(f, state.key)">
                → {{ nextStateLabel(state.key) }}
              </Button>
            </div>
          </div>
          <div v-if="!(grouped[state.key] || []).length" class="text-center p-5 text-muted-foreground text-xs">無</div>
        </div>
      </div>
    </div>

    <!-- Create modal -->
    <Teleport to="body">
      <Transition name="modal">
        <div v-if="showCreate" class="fixed inset-0 bg-[#1A1A2E]/40 flex items-center justify-center z-[100]" @click.self="showCreate = false">
          <div class="bg-surface rounded-xl p-6 w-[90%] max-w-[520px] shadow-[0_20px_60px_rgba(0,0,0,0.15)]">
            <h3 class="font-display mb-4">新增伏筆</h3>
            <div class="mb-3">
              <label class="block text-xs font-semibold text-secondary-foreground mb-1">描述 *</label>
              <textarea v-model="newFS.description" rows="3" placeholder="例：主角在第二章找到的神秘鑰匙，將在第五章開啟..." class="w-full p-2 border border-border rounded-md text-[13px] bg-surface text-foreground resize-y"></textarea>
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div class="mb-3">
                <label class="block text-xs font-semibold text-secondary-foreground mb-1">觸發條件</label>
                <input v-model="newFS.trigger_condition" placeholder="例：主角重返舊宅" class="w-full p-2 border border-border rounded-md text-[13px] bg-surface text-foreground" />
              </div>
              <div class="mb-3">
                <label class="block text-xs font-semibold text-secondary-foreground mb-1">優先級</label>
                <select v-model="newFS.priority" class="w-full p-2 border border-border rounded-md text-[13px] bg-surface text-foreground">
                  <option value="major">主要</option>
                  <option value="minor">次要</option>
                  <option value="background">背景</option>
                </select>
              </div>
              <div class="mb-3">
                <label class="block text-xs font-semibold text-secondary-foreground mb-1">埋設章節</label>
                <input v-model.number="newFS.plant_chapter" type="number" placeholder="章節號" class="w-full p-2 border border-border rounded-md text-[13px] bg-surface text-foreground" />
              </div>
              <div class="mb-3">
                <label class="block text-xs font-semibold text-secondary-foreground mb-1">截止章節</label>
                <input v-model.number="newFS.deadline_chapter" type="number" placeholder="最晚揭示章節" class="w-full p-2 border border-border rounded-md text-[13px] bg-surface text-foreground" />
              </div>
            </div>
            <div class="flex gap-2 justify-end mt-4">
              <Button variant="ghost" @click="showCreate = false">取消</Button>
              <Button @click="createFS" :disabled="!newFS.description">創建</Button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Button } from '@/components/ui/button'

const route = useRoute()
const projectId = computed(() => route.params.projectId)

const loading = ref(false)
const grouped = ref({})
const density = ref({})
const showCreate = ref(false)

const newFS = ref({
  description: '',
  trigger_condition: '',
  priority: 'minor',
  plant_chapter: null,
  deadline_chapter: null,
})

const states = [
  { key: 'planted', label: '已埋設', color: '#C9A959' },
  { key: 'partially_revealed', label: '部分揭示', color: '#59A9C9' },
  { key: 'revealed', label: '已揭示', color: '#22c55e' },
  { key: 'resolved', label: '已解決', color: '#9382BA' },
]

const total = computed(() => {
  return Object.values(grouped.value).reduce((sum, arr) => sum + arr.length, 0)
})

const densityLabel = computed(() => {
  const labels = { too_dense: '伏筆過密', too_sparse: '伏筆不足', ok: '密度適中' }
  return labels[density.value.status] || ''
})

function priorityLabel(p) {
  return { major: '主', minor: '次', background: '背景' }[p] || '次'
}

function canAdvance(state) {
  return state !== 'resolved'
}

function nextStateLabel(state) {
  const map = { planted: '部分揭示', partially_revealed: '已揭示', revealed: '已解決' }
  return map[state] || ''
}

const stateOrder = ['planted', 'partially_revealed', 'revealed', 'resolved']

function nextState(state) {
  const idx = stateOrder.indexOf(state)
  return stateOrder[idx + 1]
}

async function loadForeshadowings() {
  if (!projectId.value) return
  loading.value = true
  try {
    const res = await fetch(`http://127.0.0.1:5001/api/foreshadowing/list?project_id=${projectId.value}`)
    const data = await res.json()
    if (data.success) {
      grouped.value = data.data
    }
  } catch (e) {
    console.error('[Foreshadowing] Load failed:', e)
  } finally {
    loading.value = false
  }
}

async function loadDensity() {
  if (!projectId.value) return
  try {
    const res = await fetch(`http://127.0.0.1:5001/api/foreshadowing/density?project_id=${projectId.value}`)
    const data = await res.json()
    if (data.success) {
      density.value = data.data
    }
  } catch {}
}

async function advance(f, currentState) {
  const ns = nextState(currentState)
  try {
    const res = await fetch('http://127.0.0.1:5001/api/foreshadowing/advance', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: f.id, state: ns, project_id: projectId.value }),
    })
    const data = await res.json()
    if (data.success) {
      await Promise.all([loadForeshadowings(), loadDensity()])
    } else {
      alert(data.error)
    }
  } catch (e) {
    alert('操作失敗: ' + e.message)
  }
}

async function createFS() {
  try {
    const res = await fetch('http://127.0.0.1:5001/api/foreshadowing/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id: projectId.value, ...newFS.value }),
    })
    const data = await res.json()
    if (data.success) {
      showCreate.value = false
      newFS.value = { description: '', trigger_condition: '', priority: 'minor', plant_chapter: null, deadline_chapter: null }
      await Promise.all([loadForeshadowings(), loadDensity()])
    } else {
      alert(data.error)
    }
  } catch (e) {
    alert('創建失敗: ' + e.message)
  }
}

onMounted(() => {
  loadForeshadowings()
  loadDensity()
})
</script>

<style scoped>
.modal-enter-active, .modal-leave-active { transition: opacity 0.3s; }
.modal-enter-from, .modal-leave-to { opacity: 0; }
</style>
