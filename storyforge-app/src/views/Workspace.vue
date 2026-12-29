<template>
  <div
    class="grid min-h-screen bg-transparent grid-rows-[56px_42px_1fr_32px]"
    :style="focusMode ? {} : { gridTemplateColumns: `${sidebarCollapsed ? 72 : 260}px 1fr` }"
  >
    <!-- Sidebar -->
    <aside
      v-show="!focusMode"
      class="row-span-4 border-r border-border flex flex-col overflow-y-auto overflow-x-hidden bg-surface-glass/80 backdrop-blur-[20px] max-md:hidden transition-[width] duration-200"
      :style="{ width: sidebarCollapsed ? '72px' : '260px' }"
    >
      <!-- Brand + collapse toggle -->
      <div class="flex items-center border-b border-border h-[68px]">
        <div class="flex-1 min-w-0 px-4 pt-4 pb-3" v-if="!sidebarCollapsed">
          <h1 class="font-display text-2xl text-accent tracking-tight">
            <router-link to="/">StoryForge</router-link>
          </h1>
          <p class="text-[10px] text-muted-foreground mt-0.5 font-mono">World-Building Engine</p>
        </div>
        <div v-else class="flex-1 flex items-center justify-center pt-3">
          <router-link to="/" class="font-display text-lg text-accent">SF</router-link>
        </div>
        <button
          class="shrink-0 w-7 h-7 flex items-center justify-center rounded-md text-muted-foreground hover:text-foreground hover:bg-surface transition-colors duration-150 mr-3 mt-1"
          @click="toggleSidebarCollapse"
          :title="sidebarCollapsed ? '展開側邊欄' : '收起側邊欄'"
        >
          <ChevronLeftIcon v-if="!sidebarCollapsed" class="w-4 h-4" />
          <ChevronRightIcon v-else class="w-4 h-4" />
        </button>
      </div>

      <!-- Phase navigation -->
      <div class="py-2">
        <div v-for="phase in phases" :key="phase.key" class="mb-0.5">
          <!-- Phase header -->
          <div
            class="flex items-center gap-2 cursor-pointer select-none transition-colors duration-150 hover:bg-surface rounded-md relative"
            :class="sidebarCollapsed ? 'justify-center px-0 py-2.5 mx-2' : 'px-4 py-2.5'"
            @click="sidebarCollapsed ? null : togglePhase(phase.key)"
          >
            <!-- Collapse mode: tooltip wrapper -->
            <component
              :is="phase.lucideIcon"
              class="w-[18px] h-[18px] shrink-0 text-accent"
            />
            <span v-if="!sidebarCollapsed" class="text-[13px] font-semibold text-foreground flex-1">{{ phase.label }}</span>
            <span v-if="!sidebarCollapsed" class="text-[11px] font-mono text-muted-foreground shrink-0">
              {{ phase.steps.filter(s => s.completed).length }}/{{ phase.steps.length }}
            </span>
            <span v-if="!sidebarCollapsed" class="text-xs text-muted-foreground shrink-0 w-[14px] text-center transition-transform duration-150">
              {{ expandedPhases[phase.key] ? '▾' : '▸' }}
            </span>
          </div>

          <!-- Step list -->
          <ul v-show="expandedPhases[phase.key] || sidebarCollapsed" class="list-none pb-0.5" :class="sidebarCollapsed ? 'px-1' : 'px-2'">
            <li v-for="step in phase.steps" :key="step.page" class="mb-0.5">
              <a
                href="#"
                class="flex items-center rounded-md text-[13px] transition-all duration-150 no-underline relative"
                :class="[
                  currentPage === step.page
                    ? 'bg-accent/10 text-accent font-medium'
                    : 'text-secondary-foreground hover:bg-surface hover:text-foreground',
                  sidebarCollapsed ? 'justify-center px-0 py-2 mx-1' : 'gap-2.5 pl-7 pr-3 py-[7px]'
                ]"
                @click.prevent="navigateTo(step.page)"
                :title="sidebarCollapsed ? step.label : ''"
              >
                <div
                  v-if="currentPage === step.page"
                  class="absolute top-1 bottom-1 w-[3px] bg-accent rounded-full"
                  :class="sidebarCollapsed ? 'left-0' : 'left-0'"
                />
                <component
                  :is="step.lucideIcon"
                  class="shrink-0"
                  :class="[
                    currentPage === step.page ? 'text-accent' : 'text-muted-foreground',
                    sidebarCollapsed ? 'w-[18px] h-[18px]' : 'w-4 h-4'
                  ]"
                />
                <span v-if="!sidebarCollapsed">{{ step.label }}</span>
                <span
                  v-if="!sidebarCollapsed"
                  class="w-2 h-2 rounded-full shrink-0 ml-auto"
                  :class="step.completed ? 'bg-success' : 'border border-border-dark'"
                />
              </a>
            </li>
          </ul>
        </div>
      </div>

      <div style="flex:1" />

      <!-- Project card -->
      <div
        v-if="projectData && !sidebarCollapsed"
        class="m-3 mx-2 p-3 bg-surface border border-border rounded-md"
      >
        <h4 class="text-[13px] font-semibold mb-1">{{ projectData.name || projectId }}</h4>
        <p class="text-[11px] text-muted-foreground font-mono">
          {{ projectData.nodes || 0 }} nodes · {{ projectData.chars || 0 }} chars · v{{ currentVersion }}
        </p>
      </div>
      <!-- Collapsed mode: project icon -->
      <div
        v-if="projectData && sidebarCollapsed"
        class="flex items-center justify-center py-3"
      >
        <div class="w-8 h-8 rounded-md bg-surface border border-border flex items-center justify-center text-[11px] font-mono text-muted-foreground">
          {{ (projectData.name || projectId).charAt(0).toUpperCase() }}
        </div>
      </div>
    </aside>

    <!-- Topbar -->
    <header
      class="flex items-center justify-between px-6 border-b border-border bg-surface-glass/80 backdrop-blur-[20px] z-10"
      :style="{ gridColumn: focusMode ? '1' : '2', gridRow: '1' }"
    >
      <div class="flex gap-1 items-center">
        <span class="w-px h-5 bg-border mx-1" />
        <button
          class="px-3.5 py-1.5 rounded-full text-[13px] transition-all duration-180"
          :class="viewMode === 'workspace'
            ? 'bg-surface-alt text-foreground font-medium'
            : 'text-muted-foreground hover:text-foreground'"
          @click="viewMode = 'workspace'"
        >
          Editor
        </button>
        <button
          class="px-3.5 py-1.5 rounded-full text-[13px] transition-all duration-180"
          :class="viewMode === 'preview'
            ? 'bg-surface-alt text-foreground font-medium'
            : 'text-muted-foreground hover:text-foreground'"
          @click="viewMode = 'preview'"
        >
          Preview
        </button>
      </div>
      <div class="flex items-center gap-3">
        <span class="font-mono text-xs text-muted-foreground">{{ projectData?.name || projectId }}</span>
        <button
          class="w-9 h-9 rounded-full flex items-center justify-center text-secondary-foreground transition-all duration-180 text-base hover:bg-surface-alt hover:text-accent"
          @click="toggleTheme"
          :title="isDark ? '切換亮色' : '切換暗色'"
          aria-label="切換主題"
        >
          {{ isDark ? '☀' : '☽' }}
        </button>
      </div>
    </header>

    <!-- Version Bar -->
    <div
      class="flex items-center gap-2 px-6 border-b border-border bg-surface-glass/80 backdrop-blur-[10px] z-[5]"
      :style="{ gridColumn: focusMode ? '1' : '2', gridRow: '2' }"
    >
      <span class="mono mr-1">Version:</span>
      <button
        v-for="v in versions"
        :key="v.num"
        class="px-3 py-1 rounded-full text-xs font-mono border cursor-pointer transition-all duration-180"
        :class="currentVersion === v.num
          ? 'bg-accent text-white border-accent'
          : 'border-border text-muted-foreground hover:border-accent hover:text-foreground'"
        @click="switchVersion(v.num)"
      >
        v{{ v.num }}<span class="text-[10px] opacity-70 ml-1">{{ v.diff }}</span>
      </button>
    </div>

    <!-- Main Content -->
    <main
      class="overflow-hidden"
      :style="{ gridColumn: focusMode ? '1' : '2', gridRow: '3' }"
      v-if="viewMode !== 'preview'"
    >
      <div class="w-full h-full overflow-y-auto">
        <router-view />
      </div>
    </main>

    <!-- Preview Mode -->
    <main
      class="overflow-hidden"
      :style="{ gridColumn: focusMode ? '1' : '2', gridRow: '3' }"
      v-else
    >
      <PreviewPanel :projectData="projectData" :graphData="graphData" />
    </main>

    <!-- Status Bar -->
    <footer
      class="flex items-center gap-4 px-6 border-t border-border bg-surface-glass/80 backdrop-blur-[10px] font-mono text-[11px] text-muted-foreground overflow-x-auto whitespace-nowrap"
      :style="{ gridColumn: focusMode ? '1' : '2', gridRow: '4' }"
    >
      <span>Nodes: {{ graphData?.nodes?.length || projectData?.nodes || 0 }}</span>
      <span>Edges: {{ graphData?.edges?.length || 0 }}</span>
      <span>Graph: {{ projectData?.graph_id || '—' }}</span>
      <span style="flex:1" />
      <span
        v-if="focusMode"
        class="font-mono text-[10px] px-2 py-0.5 rounded-lg bg-accent/12 text-accent cursor-pointer"
        @click="focusMode = false"
        title="點擊退出專注模式"
      >
        專注模式
      </span>
      <button
        class="bg-transparent border-none cursor-pointer font-mono text-[11px] text-muted-foreground px-2 py-0.5 rounded transition-all duration-150 hover:bg-surface-alt hover:text-accent"
        @click="tokenStatsVisible = !tokenStatsVisible"
        title="Token 統計"
      >
        ⚡ Token
      </button>
      <span>Last saved: {{ projectData?.updated || '—' }}</span>
    </footer>

    <!-- Token Stats floating panel -->
    <Teleport to="body">
      <Transition name="slide">
        <TokenStatsPanel
          v-if="tokenStatsVisible"
          :project-id="projectId"
          @close="tokenStatsVisible = false"
          class="fixed right-6 bottom-10 h-[calc(100vh-120px)] z-50 shadow-[-4px_0_20px_rgba(0,0,0,0.08)] rounded-l-lg"
        />
      </Transition>
    </Teleport>

    <!-- Command Palette -->
    <CommandPalette
      :visible="commandPaletteVisible"
      @close="commandPaletteVisible = false"
      @execute="onCommand"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'

import PreviewPanel from '../workspace/PreviewPanel.vue'
import TokenStatsPanel from '../components/TokenStatsPanel.vue'
import CommandPalette from '../components/CommandPalette.vue'
import { useKeyboardShortcuts } from '../composables/useKeyboardShortcuts'

// Lucide icons
import {
  ChevronLeftIcon,
  ChevronRightIcon,
  DatabaseIcon,
  NetworkIcon,
  UsersIcon,
  PlayCircleIcon,
  ShieldCheckIcon,
  SearchIcon,
  FileDownIcon,
  MessageSquareIcon,
  HistoryIcon,
  LayoutDashboardIcon,
  FileTextIcon,
  BookOpenIcon,
  PenToolIcon,
  TriangleIcon,
  GitBranchIcon,
  SparklesIcon,
} from 'lucide-vue-next'

const router = useRouter()
const route = useRoute()
const projectStore = useProjectStore()

const props = defineProps({
  projectId: String
})

const { projectData, graphData } = storeToRefs(projectStore)

const currentPage = computed(() => {
  if (route.name === 'data-source' || route.name === 'data-source-index') return 'data-source'
  if (route.name) return route.name
  return null
})
const currentVersion = ref(1)
const viewMode = ref('workspace')
const isDark = ref(false)
const tokenStatsVisible = ref(false)
const focusMode = ref(false)
const commandPaletteVisible = ref(false)

// Sidebar collapse state — persisted to localStorage
const sidebarCollapsed = ref(
  localStorage.getItem('storyforge.sidebar.collapsed') === 'true'
)
const toggleSidebarCollapse = () => {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem('storyforge.sidebar.collapsed', String(sidebarCollapsed.value))
}

const versions = ref([
  { num: 1, diff: 'initial' }
])

const expandedPhases = ref({
  construct: true,
  simulate: true,
  export: false,
  cockpit: true
})

const togglePhase = (key) => {
  expandedPhases.value[key] = !expandedPhases.value[key]
}

const phases = computed(() => {
  const hasNodes = (projectData.value?.nodes || 0) > 0
  const hasGraphId = !!projectData.value?.graph_id
  const hasVault = !!projectData.value?.vault_path
  const hasOntology = !!projectData.value?.ontology

  return [
    {
      key: 'construct',
      label: '構建世界',
      icon: '◆',
      lucideIcon: DatabaseIcon,
      steps: [
        { page: 'data-source', label: '數據源', completed: hasOntology || (hasVault && hasNodes), lucideIcon: DatabaseIcon },
        { page: 'graph', label: '圖譜構建', completed: !!graphData.value?.nodes?.length || hasNodes, lucideIcon: NetworkIcon },
      ]
    },
    {
      key: 'simulate',
      label: '推演模擬',
      icon: '◈',
      lucideIcon: UsersIcon,
      steps: [
        { page: 'characters', label: '角色建模', completed: !!projectData.value?.profiles?.length, lucideIcon: UsersIcon },
        { page: 'simulation', label: '敘事模擬', completed: !!projectData.value?.timeline?.length, lucideIcon: PlayCircleIcon },
      ]
    },
    {
      key: 'export',
      label: '分析匯出',
      icon: '◇',
      lucideIcon: ShieldCheckIcon,
      steps: [
        { page: 'audit', label: '敘事審計', completed: !!projectData.value?.audit_report, lucideIcon: ShieldCheckIcon },
        { page: 'research', label: '深度研究', completed: false, lucideIcon: SearchIcon },
        { page: 'export', label: '大綱導出', completed: false, lucideIcon: FileDownIcon },
        { page: 'interaction', label: '深度互動', completed: false, lucideIcon: MessageSquareIcon },
        { page: 'versions', label: '版本歷史', completed: !!projectData.value?.versions?.length, lucideIcon: HistoryIcon },
      ]
    },
    {
      key: 'cockpit',
      label: '作家駕駛艙',
      icon: '⎈',
      lucideIcon: LayoutDashboardIcon,
      steps: [
        { page: 'cockpit', label: '工作區', completed: false, lucideIcon: LayoutDashboardIcon },
        { page: 'vault', label: 'Vault 編輯', completed: hasVault, lucideIcon: FileTextIcon },
        { page: 'chapters', label: '章節管理', completed: false, lucideIcon: BookOpenIcon },
        { page: 'drafting', label: 'AI 寫作', completed: false, lucideIcon: PenToolIcon },
        { page: 'prism', label: '意識稜鏡', completed: false, lucideIcon: TriangleIcon },
        { page: 'wiki-graph', label: 'Wikilink 圖', completed: false, lucideIcon: GitBranchIcon },
        { page: 'foreshadowing', label: '伏筆追蹤', completed: false, lucideIcon: SparklesIcon },
      ]
    }
  ]
})

watch(currentPage, (page) => {
  for (const phase of phases.value) {
    if (phase.steps.some(s => s.page === page) && !expandedPhases.value[phase.key]) {
      expandedPhases.value[phase.key] = true
    }
  }
}, { immediate: true })

const navigateTo = (page) => {
  viewMode.value = 'workspace'
  router.push({ name: page })
}

const toggleTheme = () => {
  isDark.value = !isDark.value
  document.documentElement.setAttribute('data-theme', isDark.value ? 'dark' : 'light')
}

const switchVersion = (v) => {
  currentVersion.value = v
}

const refreshGraph = () => {
  projectStore.refreshGraph()
}

useKeyboardShortcuts({
  save: () => {
    window.dispatchEvent(new CustomEvent('storyforge:save'))
  },
  focusMode: () => { focusMode.value = !focusMode.value },
  history: () => { window.dispatchEvent(new CustomEvent('storyforge:toggle-history')) },
  commandPalette: () => { commandPaletteVisible.value = !commandPaletteVisible.value },
})

function onCommand(action) {
  switch (action) {
    case 'save': window.dispatchEvent(new CustomEvent('storyforge:save')); break
    case 'focusMode': focusMode.value = !focusMode.value; break
    case 'history': window.dispatchEvent(new CustomEvent('storyforge:toggle-history')); break
    case 'sidebar': focusMode.value = !focusMode.value; break
    case 'syncGraph': window.dispatchEvent(new CustomEvent('storyforge:sync-graph')); break
    case 'refreshGraph': projectStore.refreshGraph(); break
    case 'immersive': focusMode.value = !focusMode.value; window.dispatchEvent(new CustomEvent('storyforge:immersive')); break
    case 'styleCheck': window.dispatchEvent(new CustomEvent('storyforge:style-check')); break
    case 'causalTrace': window.dispatchEvent(new CustomEvent('storyforge:causal-trace')); break
    default: break
  }
}

onMounted(() => {
  projectStore.loadProject(props.projectId)
})

watch(() => props.projectId, (newId) => {
  projectStore.loadProject(newId)
})
</script>

<style scoped>
/* Vue transition — slide panel */
.slide-enter-active,
.slide-leave-active { transition: transform 0.3s ease, opacity 0.3s ease; }
.slide-enter-from,
.slide-leave-to { transform: translateX(100%); opacity: 0; }
</style>
