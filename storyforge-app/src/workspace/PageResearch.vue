<template>
  <div class="p-6">
    <div class="mb-6">
      <h2>🔍 實體研究與深度分析</h2>
      <p class="text-muted-foreground text-sm">基於知識圖譜與模擬數據，針對特定角色或事件進行深度挖掘。</p>
    </div>

    <div class="grid grid-cols-[350px_1fr] gap-5">
      <!-- Left: Analysis Controls -->
      <div>
        <Card class="mb-5">
          <h3 class="text-base mb-4 text-accent">發起新研究</h3>
          <div class="mb-4">
            <label class="block text-xs text-muted-foreground mb-1">研究對象 (角色名/關鍵詞)</label>
            <input v-model="targetEntity" placeholder="輸入要研究的名稱..."
              class="w-full bg-surface-dark border border-border rounded-md px-3 py-2 text-foreground text-sm" />
          </div>
          <div class="mb-4">
            <label class="block text-xs text-muted-foreground mb-1">研究深度</label>
            <select v-model="depth"
              class="w-full bg-surface-dark border border-border rounded-md px-3 py-2 text-foreground text-sm">
              <option :value="1">Level 1: 基礎關係</option>
              <option :value="2">Level 2: 因果鏈結</option>
              <option :value="3">Level 3: 隱藏動機預測</option>
            </select>
          </div>
          <Button @click="startAnalysis" :disabled="analyzing" class="w-full">
            {{ analyzing ? '分析中...' : '開始深度分析' }}
          </Button>

          <div v-if="taskId" class="mt-3 text-xs text-warning flex items-center gap-2">
            <span class="pulse"></span>
            正在執行任務: {{ taskId }}
          </div>
        </Card>

        <Card class="max-h-[400px] overflow-y-auto">
          <h3 class="text-base mb-4 text-accent">已發現的研究節點 ({{ nodes.length }})</h3>
          <div v-for="node in nodes" :key="node.id"
            class="p-2.5 rounded-md bg-white/5 mb-2 border-l-[3px] border-border"
            :class="{
              'border-l-warning': node.node_type === 'hypothesis',
              'border-l-accent': node.node_type === 'concept',
              'border-l-[#59A9C9]': node.node_type === 'reference'
            }">
            <div class="text-[10px] uppercase text-muted-foreground">{{ node.node_type }}</div>
            <div class="text-[13px] font-semibold my-0.5">{{ node.title }}</div>
            <div class="text-[11px] opacity-70">{{ node.status }}</div>
          </div>
        </Card>
      </div>

      <!-- Right: Research Graph Display (Placeholder for now) -->
      <div class="bg-surface-glass/80 border border-border rounded-xl flex items-center justify-center min-h-[600px] relative">
        <div v-if="!nodes.length" class="text-center text-muted-foreground">
          <div class="text-5xl mb-3 opacity-30">🕸️</div>
          <p>尚未生成研究數據。請在左側選擇對象並開始分析。</p>
        </div>
        <div v-else class="w-full h-full p-5">
           <!-- Ideally use Vue Flow or D3 here -->
           <div class="font-semibold mb-3">研究圖譜預覽</div>
           <div class="font-mono text-xs">
             <div v-for="edge in edges" :key="edge.id" class="mb-1 p-1 bg-black/20">
               {{ edge.source_id }} → [{{ edge.relation_type }}] → {{ edge.target_id }}
             </div>
           </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { analyzeResearch, getResearchTaskStatus, getResearchNodes, getResearchEdges } from '../api/research'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'

const route = useRoute()
const projectId = route.params.projectId

const targetEntity = ref('')
const depth = ref(2)
const analyzing = ref(false)
const taskId = ref(null)
const nodes = ref([])
const edges = ref([])

const loadData = async () => {
  try {
    const [nodeRes, edgeRes] = await Promise.all([
      getResearchNodes(projectId),
      getResearchEdges(projectId)
    ])
    nodes.value = nodeRes.data.data || []
    edges.value = edgeRes.data.data || []
  } catch (err) {
    console.error('Failed to load research data', err)
  }
}

const startAnalysis = async () => {
  if (!targetEntity.value) return
  analyzing.value = true
  try {
    const res = await analyzeResearch({
      project_id: projectId,
      target_entity: targetEntity.value,
      depth: depth.value
    })
    if (res.data.success) {
      taskId.value = res.data.task_id
      // Poll for status or just wait
      setTimeout(() => {
        analyzing.value = false
        loadData()
      }, 5000)
    }
  } catch (err) {
    console.error('Analysis failed', err)
    analyzing.value = false
  }
}

onMounted(loadData)
</script>

<style scoped>
.pulse {
  width: 8px; height: 8px;
  background: var(--warning);
  border-radius: 50%;
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0% { transform: scale(0.9); opacity: 1; }
  70% { transform: scale(1.5); opacity: 0; }
  100% { transform: scale(0.9); opacity: 0; }
}
</style>
