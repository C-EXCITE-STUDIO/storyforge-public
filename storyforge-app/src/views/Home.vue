<template>
  <div class="max-w-[1000px] mx-auto px-6 py-16 min-h-screen">
    <!-- Hero -->
    <div class="text-center mb-12">
      <h1 class="font-display text-7xl text-accent mb-2 tracking-tight">StoryForge</h1>
      <p class="text-base text-secondary-foreground max-w-[480px] mx-auto">
        小說世界觀建模與敘事模擬引擎
      </p>
    </div>

    <!-- Header -->
    <div class="flex justify-between items-center mb-6">
      <h2 class="font-display text-3xl">Projects</h2>
      <BookEditor v-if="editingBook"  @close="editingBook=false" />
      <Button variant="outline" @click="editingBook=true">全書編輯室</Button>
      <Button @click="showModal = true">+ New Project</Button>
    </div>

    <!-- Project Cards -->
    <div v-if="projects.length" class="mt-10 pt-5 relative">
      <!-- Section divider -->
      <div class="flex items-center justify-center gap-6 mb-8">
        <div class="flex-1 h-px max-w-[300px] bg-gradient-to-r from-transparent via-border to-transparent" />
        <span class="text-xs font-medium text-muted-foreground tracking-[3px] uppercase font-mono">推演記錄</span>
        <div class="flex-1 h-px max-w-[300px] bg-gradient-to-r from-transparent via-border to-transparent" />
      </div>

      <div class="relative flex justify-center" :class="isExpanded ? '' : 'min-h-[320px]'">
        <div
          v-for="(p, index) in projects"
          :key="p.id"
          class="absolute w-[280px] bg-surface border border-border px-4 py-3.5 cursor-pointer transition-[transform,opacity,box-shadow] duration-300 ease-[cubic-bezier(0.23,1,0.32,1)]"
          :class="{ 'hover:shadow-[0_10px_24px_rgba(0,0,0,0.08)] hover:border-muted-foreground': hoveringIdx === index }"
          :style="getCardStyle(index)"
          @mouseenter="hoveringIdx = index"
          @mouseleave="hoveringIdx = null"
          @click="openProject(p)"
        >
          <!-- Card header -->
          <div class="flex justify-between items-center mb-2.5 pb-2.5 border-b border-border font-mono text-[11px]">
            <span class="text-muted-foreground font-medium">{{ formatId(p.id) }}</span>
            <div class="flex gap-1.5">
              <span class="text-xs" :class="p.ontology ? 'text-accent' : 'text-border opacity-50'" title="本體設計">◇</span>
              <span class="text-xs" :class="p.graph_id ? 'text-success' : 'text-border opacity-50'" title="圖譜構建">◈</span>
              <span class="text-xs" :class="p.report_id ? 'text-[#59A9C9]' : 'text-border opacity-50'" title="敘事審計">◆</span>
            </div>
          </div>

          <!-- Card body -->
          <h3 class="text-[15px] font-bold text-foreground mb-1 truncate transition-colors duration-300"
            :class="hoveringIdx === index ? 'text-accent' : ''"
          >{{ p.name }}</h3>
          <p class="text-xs text-secondary-foreground mb-3 leading-relaxed h-9 overflow-hidden line-clamp-2">{{ truncate(p.desc, 60) }}</p>

          <!-- Stats -->
          <div class="flex gap-2.5 text-[11px] font-mono text-muted-foreground">
            <span>{{ p.nodes || 0 }} nodes</span>
            <span>{{ p.chars || 0 }} chars</span>
            <span>v{{ p.version || 1 }}</span>
          </div>

          <!-- Footer -->
          <div class="flex justify-between items-center pt-2.5 mt-2.5 border-t border-border text-[11px] font-mono">
            <span class="text-muted-foreground">{{ p.updated }}</span>
            <span class="flex items-center gap-1 font-semibold" :class="progressColor(p)">
              <span class="text-[8px]">●</span>
              {{ progressLabel(p) }}
            </span>
          </div>

          <!-- Bottom accent line -->
          <div
            class="absolute bottom-0 left-0 h-0.5 bg-accent transition-[width] duration-500 ease-[cubic-bezier(0.23,1,0.32,1)]"
            :class="hoveringIdx === index ? 'w-full' : 'w-0'"
          />
        </div>
      </div>

      <!-- Expand toggle -->
      <button
        v-if="projects.length > 3"
        class="flex items-center justify-center gap-1.5 w-full mt-5 py-2.5 border border-dashed border-border rounded-md bg-transparent text-muted-foreground text-xs cursor-pointer transition-all duration-200 hover:border-accent hover:text-accent"
        @click="isExpanded = !isExpanded"
      >
        {{ isExpanded ? '收起' : `展開全部（${projects.length}）` }}
        <span class="transition-transform duration-300" :class="isExpanded ? 'rotate-180' : ''">▾</span>
      </button>
    </div>

    <!-- Empty State -->
    <div v-else class="text-center py-20 px-6 text-muted-foreground">
      <h3 class="font-display text-2xl mb-2 text-secondary-foreground">開始你的第一個世界觀建模項目</h3>
      <p>點擊「+ New Project」創建</p>
    </div>

    <!-- New Project Modal -->
    <Teleport to="body">
      <Transition name="modal">
        <div v-if="showModal" class="fixed inset-0 bg-[rgba(26,26,46,0.4)] flex items-center justify-center z-[100] backdrop-blur-[4px]" @click.self="showModal = false">
          <Card class="w-[90%] max-w-[440px]">
            <CardHeader>
              <h3 class="font-display text-[22px]">創建新項目</h3>
            </CardHeader>
            <CardContent class="space-y-3">
              <div>
                <label for="project-name" class="block text-[13px] font-medium mb-1 text-secondary-foreground">項目名稱</label>
                <input
                  id="project-name"
                  v-model="newProject.name"
                  type="text"
                  placeholder="例：三體世界觀"
                  class="w-full px-3 py-2 border border-border rounded-md bg-surface text-foreground focus:outline-none focus:border-accent"
                />
              </div>
              <div>
                <label for="project-desc" class="block text-[13px] font-medium mb-1 text-secondary-foreground">項目描述</label>
                <textarea
                  id="project-desc"
                  v-model="newProject.desc"
                  rows="3"
                  placeholder="簡述你的世界觀設定..."
                  class="w-full px-3 py-2 border border-border rounded-md bg-surface text-foreground focus:outline-none focus:border-accent resize-y"
                />
              </div>
              <div>
                <label for="project-requirement" class="block text-[13px] font-medium mb-1 text-secondary-foreground">模擬需求</label>
                <textarea
                  id="project-requirement"
                  v-model="newProject.requirement"
                  rows="4"
                  placeholder="描述你想模擬的故事場景..."
                  class="w-full px-3 py-2 border border-border rounded-md bg-surface text-foreground focus:outline-none focus:border-accent resize-y"
                />
              </div>
              <div class="flex justify-end gap-2 pt-2">
                <Button variant="ghost" @click="showModal = false">取消</Button>
                <Button @click="createProject">創建並上傳文檔</Button>
              </div>
            </CardContent>
          </Card>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import BookEditor from '../workspace/components/BookEditor.vue'
const editingBook = ref(false)
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getProjects } from '../api/project'
import { Button } from '@/components/ui/button'
import { Card, CardHeader, CardContent } from '@/components/ui/card'

const router = useRouter()
const showModal = ref(false)
const projects = ref([])
const newProject = ref({
  name: '',
  desc: '',
  requirement: ''
})

const isExpanded = ref(false)
const hoveringIdx = ref(null)

const CARD_W = 280
const CARD_H = 260
const CARD_GAP = 20
const PER_ROW = 3

const getCardStyle = (index) => {
  const total = projects.value.length
  const ease = 'transform 600ms cubic-bezier(0.23,1,0.32,1), opacity 600ms cubic-bezier(0.23,1,0.32,1), box-shadow 0.3s ease'

  if (isExpanded.value) {
    const row = Math.floor(index / PER_ROW)
    const col = index % PER_ROW
    const rowCount = Math.min(PER_ROW, total - row * PER_ROW)
    const rowW = rowCount * CARD_W + (rowCount - 1) * CARD_GAP
    const startX = -(rowW / 2) + (CARD_W / 2)
    const x = startX + col * (CARD_W + CARD_GAP)
    const y = 20 + row * (CARD_H + CARD_GAP)

    return {
      transform: `translate(${x}px, ${y}px) rotate(0deg) scale(1)`,
      zIndex: 100 + index,
      opacity: 1,
      transition: ease
    }
  }

  const visible = Math.min(total, 5)
  const ci = (visible - 1) / 2
  const offset = index - Math.floor((total - visible) / 2) - ci
  if (Math.abs(offset) > ci + 0.5) {
    return { transform: 'scale(0)', opacity: 0, pointerEvents: 'none', transition: ease }
  }

  const x = offset * 40
  const y = 20 + Math.abs(offset) * 10
  const r = offset * 3
  const s = 0.96 - Math.abs(offset) * 0.04

  return {
    transform: `translate(${x}px, ${y}px) rotate(${r}deg) scale(${s})`,
    zIndex: 10 + Math.round(ci - Math.abs(offset)) * 2,
    opacity: 1 - Math.abs(offset) * 0.1,
    transition: ease
  }
}

const progressColor = (p) => {
  if (p.report_id) return 'text-success'
  if (p.graph_id) return 'text-warning'
  return 'text-muted-foreground'
}

const progressLabel = (p) => {
  if (p.report_id) return '已完成'
  if (p.simulation_run) return '模擬中'
  if (p.graph_id) return '構建中'
  return '草稿'
}

const formatId = (id) => {
  if (!id) return 'PROJ'
  return id.replace('proj_', '').slice(0, 6).toUpperCase()
}

const truncate = (text, max) => {
  if (!text) return ''
  return text.length > max ? text.slice(0, max) + '...' : text
}

const loadProjects = async () => {
  try {
    const res = await getProjects()
    if (res.success && res.data) {
      const list = Array.isArray(res.data) ? res.data : (res.data.projects || [])
      projects.value = list.map(p => ({
        id: p.project_id,
        name: p.name || '未命名項目',
        desc: p.description || p.analysis_summary || '',
        status: p.status || 'draft',
        nodes: p.entity_count || 0,
        chars: p.character_count || 0,
        version: p.version || 1,
        updated: p.updated_at || p.created_at || '',
        ontology: p.ontology || null,
        graph_id: p.graph_id || null,
        simulation_run: p.simulation_run || null,
        report_id: p.report_id || null
      }))
    }
  } catch (e) {
    console.warn('Failed to load projects:', e)
  }
}

const openProject = (p) => {
  router.push(`/project/${p.id}/data-source`)
}

const createProject = () => {
  if (!newProject.value.name.trim()) return
  const data = { ...newProject.value }
  sessionStorage.setItem('storyforge_new_project', JSON.stringify(data))
  showModal.value = false
  router.push('/project/new/data-source')
}

onMounted(loadProjects)
</script>

<style scoped>
.modal-enter-active,
.modal-leave-active { transition: opacity 0.3s ease; }
.modal-enter-from,
.modal-leave-to { opacity: 0; }
</style>
