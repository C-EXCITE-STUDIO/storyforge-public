<template>
  <div class="relative w-full h-full overflow-hidden bg-surface-alt" style="background-image: radial-gradient(var(--color-border) 1.5px, transparent 1.5px); background-size: 24px 24px;">
    <div class="absolute top-0 left-0 right-0 px-5 py-4 z-10 flex justify-between items-center pointer-events-none" style="background: linear-gradient(to bottom, var(--color-surface), transparent);">
      <span class="text-sm font-semibold text-foreground pointer-events-auto">Graph Relationship Visualization</span>
      <!-- 顶部工具栏 (Internal Top Right) -->
      <div class="pointer-events-auto flex gap-2.5 items-center">
        <button
          class="h-8 px-3 border border-border bg-surface rounded-md flex items-center justify-center gap-1.5 cursor-pointer text-secondary-foreground transition-all duration-200 shadow-sm text-[13px] hover:bg-surface-alt hover:text-foreground hover:border-border disabled:opacity-50"
          @click="$emit('refresh')"
          :disabled="loading"
          title="刷新图谱"
        >
          <span class="text-sm" :class="{ 'animate-spin': loading }">↻</span>
          <span class="text-xs">Refresh</span>
        </button>
        <button
          class="h-8 px-3 border border-border bg-surface rounded-md flex items-center justify-center gap-1.5 cursor-pointer text-secondary-foreground transition-all duration-200 shadow-sm text-[13px] hover:bg-surface-alt hover:text-foreground hover:border-border"
          @click="$emit('toggle-maximize')"
          title="最大化/还原"
        >
          <span>⛶</span>
        </button>
      </div>
    </div>

    <div class="w-full h-full" ref="graphContainer">
      <!-- 图谱可视化 -->
      <div v-if="graphData" class="w-full h-full block">
        <svg ref="graphSvg" class="w-full h-full block"></svg>

        <!-- 构建中/模拟中提示 -->
        <div v-if="currentPhase === 1 || isSimulating" class="absolute bottom-40 left-1/2 -translate-x-1/2 bg-[rgba(26,26,46,0.85)] backdrop-blur-[8px] text-white py-2.5 px-5 rounded-[30px] text-[13px] flex items-center gap-2.5 shadow-[0_4px_20px_rgba(0,0,0,0.15)] border border-white/10 font-medium tracking-wide z-[100]">
          <div class="flex items-center justify-center animate-breathe">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="w-[18px] h-[18px] text-[var(--color-success)]">
              <path d="M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.96.44 2.5 2.5 0 0 1-2.96-3.08 3 3 0 0 1-.34-5.58 2.5 2.5 0 0 1 1.32-4.24 2.5 2.5 0 0 1 4.44-4.04z" />
              <path d="M14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.96.44 2.5 2.5 0 0 0 2.96-3.08 3 3 0 0 0 .34-5.58 2.5 2.5 0 0 0-1.32-4.24 2.5 2.5 0 0 0-4.44-4.04z" />
            </svg>
          </div>
          {{ isSimulating ? 'GraphRAG长短期记忆实时更新中' : '实时更新中...' }}
        </div>

        <!-- 模拟结束后的提示 -->
        <div v-if="showSimulationFinishedHint" class="absolute bottom-40 left-1/2 -translate-x-1/2 bg-[rgba(26,26,46,0.85)] backdrop-blur-[8px] text-white py-2.5 px-5 rounded-[30px] text-[13px] flex items-center gap-2.5 shadow-[0_4px_20px_rgba(0,0,0,0.15)] border border-white/10 font-medium tracking-wide z-[100]">
          <div class="flex items-center justify-center">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="w-[18px] h-[18px] text-white">
              <circle cx="12" cy="12" r="10"></circle>
              <line x1="12" y1="16" x2="12" y2="12"></line>
              <line x1="12" y1="8" x2="12.01" y2="8"></line>
            </svg>
          </div>
          <span class="flex-1 whitespace-nowrap">还有少量内容处理中，建议稍后手动刷新图谱</span>
          <button
            class="flex items-center justify-center w-[22px] h-[22px] bg-white/20 border-none rounded-full cursor-pointer text-white transition-all duration-200 ml-2 shrink-0 hover:bg-white/35 hover:scale-110"
            @click="dismissFinishedHint"
            title="关闭提示"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
          </button>
        </div>

        <!-- 节点/边详情面板 -->
        <div v-if="selectedItem" class="absolute top-[60px] right-5 w-80 max-h-[calc(100%-100px)] bg-surface border border-border rounded-[10px] shadow-[0_8px_32px_rgba(0,0,0,0.1)] overflow-hidden font-body text-[13px] z-20 flex flex-col">
          <div class="flex justify-between items-center px-4 py-3.5 bg-surface-alt border-b border-border shrink-0">
            <span class="font-semibold text-foreground text-sm">{{ selectedItem.type === 'node' ? 'Node Details' : 'Relationship' }}</span>
            <span v-if="selectedItem.type === 'node'" class="px-2.5 py-1 rounded-xl text-[11px] font-medium ml-auto mr-3" :style="{ background: selectedItem.color, color: '#fff' }">
              {{ selectedItem.entityType }}
            </span>
            <button class="bg-none border-none text-xl cursor-pointer text-muted-foreground leading-none p-0 transition-colors duration-200 hover:text-foreground" @click="closeDetailPanel">×</button>
          </div>

          <!-- 节点详情 -->
          <div v-if="selectedItem.type === 'node'" class="px-4 py-4 overflow-y-auto flex-1">
            <div class="mb-3 flex flex-wrap gap-1">
              <span class="text-muted-foreground text-xs font-medium min-w-[80px]">Name:</span>
              <span class="text-foreground flex-1 break-words">{{ selectedItem.data.name }}</span>
            </div>
            <div class="mb-3 flex flex-wrap gap-1">
              <span class="text-muted-foreground text-xs font-medium min-w-[80px]">UUID:</span>
              <span class="font-mono text-[11px] text-secondary-foreground flex-1 break-words">{{ selectedItem.data.uuid }}</span>
            </div>
            <div class="mb-3 flex flex-wrap gap-1" v-if="selectedItem.data.created_at">
              <span class="text-muted-foreground text-xs font-medium min-w-[80px]">Created:</span>
              <span class="text-foreground flex-1 break-words">{{ formatDateTime(selectedItem.data.created_at) }}</span>
            </div>

            <!-- Properties -->
            <div class="mt-4 pt-3.5 border-t border-border" v-if="selectedItem.data.attributes && Object.keys(selectedItem.data.attributes).length > 0">
              <div class="text-xs font-semibold text-secondary-foreground mb-2.5">Properties:</div>
              <div class="flex flex-col gap-2">
                <div v-for="(value, key) in selectedItem.data.attributes" :key="key" class="flex gap-2">
                  <span class="text-muted-foreground font-medium min-w-[90px]">{{ key }}:</span>
                  <span class="text-foreground flex-1">{{ value || 'None' }}</span>
                </div>
              </div>
            </div>

            <!-- Summary -->
            <div class="mt-4 pt-3.5 border-t border-border" v-if="selectedItem.data.summary">
              <div class="text-xs font-semibold text-secondary-foreground mb-2.5">Summary:</div>
              <div class="leading-relaxed text-foreground text-xs">{{ selectedItem.data.summary }}</div>
            </div>

            <!-- Labels -->
            <div class="mt-4 pt-3.5 border-t border-border" v-if="selectedItem.data.labels && selectedItem.data.labels.length > 0">
              <div class="text-xs font-semibold text-secondary-foreground mb-2.5">Labels:</div>
              <div class="flex flex-wrap gap-2">
                <span v-for="label in selectedItem.data.labels" :key="label" class="inline-block px-3 py-1 bg-surface-alt border border-border rounded-2xl text-[11px] text-secondary-foreground">
                  {{ label }}
                </span>
              </div>
            </div>
          </div>

          <!-- 边详情 -->
          <div v-else class="px-4 py-4 overflow-y-auto flex-1">
            <!-- 自环组详情 -->
            <template v-if="selectedItem.data.isSelfLoopGroup">
              <div class="bg-surface-alt p-3 rounded-lg mb-4 text-[13px] font-medium text-foreground leading-relaxed break-words flex items-center gap-2 border border-border bg-gradient-to-br from-surface-alt to-surface">
                {{ selectedItem.data.source_name }} - Self Relations
                <span class="ml-auto text-[11px] text-secondary-foreground bg-surface px-2 py-0.5 rounded-[10px]">{{ selectedItem.data.selfLoopCount }} items</span>
              </div>

              <div class="flex flex-col gap-2.5">
                <div
                  v-for="(loop, idx) in selectedItem.data.selfLoopEdges"
                  :key="loop.uuid || idx"
                  class="bg-surface-alt border border-border rounded-lg"
                  :class="{ 'bg-surface-alt': expandedSelfLoops.has(loop.uuid || idx) }"
                >
                  <div
                    class="flex items-center gap-2 px-3 py-2.5 bg-surface-alt cursor-pointer transition-colors duration-200 hover:bg-border"
                    :class="{ '!bg-border': expandedSelfLoops.has(loop.uuid || idx) }"
                    @click="toggleSelfLoop(loop.uuid || idx)"
                  >
                    <span class="text-[10px] font-semibold text-muted-foreground bg-border px-1.5 py-0.5 rounded">{{ idx + 1 }}</span>
                    <span class="text-xs font-medium text-foreground flex-1">{{ loop.name || loop.fact_type || 'RELATED' }}</span>
                    <span class="w-5 h-5 flex items-center justify-center text-sm font-semibold text-muted-foreground bg-border rounded transition-all duration-200">{{ expandedSelfLoops.has(loop.uuid || idx) ? '−' : '+' }}</span>
                  </div>

                  <div class="px-3 py-3 border-t border-border" v-show="expandedSelfLoops.has(loop.uuid || idx)">
                    <div class="mb-2 flex flex-wrap gap-1" v-if="loop.uuid">
                      <span class="text-muted-foreground text-[11px] font-medium min-w-[60px]">UUID:</span>
                      <span class="font-mono text-[11px] text-secondary-foreground flex-1 break-words">{{ loop.uuid }}</span>
                    </div>
                    <div class="mb-2 flex flex-wrap gap-1" v-if="loop.fact">
                      <span class="text-muted-foreground text-[11px] font-medium min-w-[60px]">Fact:</span>
                      <span class="text-foreground leading-relaxed flex-1 break-words">{{ loop.fact }}</span>
                    </div>
                    <div class="mb-2 flex flex-wrap gap-1" v-if="loop.fact_type">
                      <span class="text-muted-foreground text-[11px] font-medium min-w-[60px]">Type:</span>
                      <span class="text-foreground flex-1">{{ loop.fact_type }}</span>
                    </div>
                    <div class="mb-2 flex flex-wrap gap-1" v-if="loop.created_at">
                      <span class="text-muted-foreground text-[11px] font-medium min-w-[60px]">Created:</span>
                      <span class="text-foreground flex-1">{{ formatDateTime(loop.created_at) }}</span>
                    </div>
                    <div v-if="loop.episodes && loop.episodes.length > 0" class="mt-2">
                      <span class="text-muted-foreground text-[11px] font-medium">Episodes:</span>
                      <div class="flex flex-row flex-wrap gap-1 mt-1">
                        <span v-for="ep in loop.episodes" :key="ep" class="inline-block px-1.5 py-1 bg-surface-alt border border-border rounded font-mono text-[9px] text-secondary-foreground break-all">{{ ep }}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </template>

            <!-- 普通边详情 -->
            <template v-else>
              <div class="bg-surface-alt p-3 rounded-lg mb-4 text-[13px] font-medium text-foreground leading-relaxed break-words">
                {{ selectedItem.data.source_name }} → {{ selectedItem.data.name || 'RELATED_TO' }} → {{ selectedItem.data.target_name }}
              </div>

              <div class="mb-3 flex flex-wrap gap-1">
                <span class="text-muted-foreground text-xs font-medium min-w-[80px]">UUID:</span>
                <span class="font-mono text-[11px] text-secondary-foreground flex-1 break-words">{{ selectedItem.data.uuid }}</span>
              </div>
              <div class="mb-3 flex flex-wrap gap-1">
                <span class="text-muted-foreground text-xs font-medium min-w-[80px]">Label:</span>
                <span class="text-foreground flex-1">{{ selectedItem.data.name || 'RELATED_TO' }}</span>
              </div>
              <div class="mb-3 flex flex-wrap gap-1">
                <span class="text-muted-foreground text-xs font-medium min-w-[80px]">Type:</span>
                <span class="text-foreground flex-1">{{ selectedItem.data.fact_type || 'Unknown' }}</span>
              </div>
              <div class="mb-3 flex flex-wrap gap-1" v-if="selectedItem.data.fact">
                <span class="text-muted-foreground text-xs font-medium min-w-[80px]">Fact:</span>
                <span class="text-foreground leading-relaxed flex-1 break-words">{{ selectedItem.data.fact }}</span>
              </div>

              <!-- Episodes -->
              <div class="mt-4 pt-3.5 border-t border-border" v-if="selectedItem.data.episodes && selectedItem.data.episodes.length > 0">
                <div class="text-xs font-semibold text-secondary-foreground mb-2.5">Episodes:</div>
                <div class="flex flex-col gap-1.5">
                  <span v-for="ep in selectedItem.data.episodes" :key="ep" class="inline-block px-2.5 py-1.5 bg-surface-alt border border-border rounded-md font-mono text-[10px] text-secondary-foreground break-all">
                    {{ ep }}
                  </span>
                </div>
              </div>

              <div class="mb-3 flex flex-wrap gap-1" v-if="selectedItem.data.created_at">
                <span class="text-muted-foreground text-xs font-medium min-w-[80px]">Created:</span>
                <span class="text-foreground flex-1">{{ formatDateTime(selectedItem.data.created_at) }}</span>
              </div>
              <div class="mb-3 flex flex-wrap gap-1" v-if="selectedItem.data.valid_at">
                <span class="text-muted-foreground text-xs font-medium min-w-[80px]">Valid From:</span>
                <span class="text-foreground flex-1">{{ formatDateTime(selectedItem.data.valid_at) }}</span>
              </div>
            </template>
          </div>
        </div>
      </div>

      <!-- 加载状态 -->
      <div v-else-if="loading" class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 text-center text-muted-foreground">
        <div class="w-10 h-10 border-[3px] border-border border-t-accent rounded-full animate-spin mx-auto mb-4"></div>
        <p class="m-0">图谱数据加载中...</p>
      </div>

      <!-- 等待/空状态 -->
      <div v-else class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 text-center text-muted-foreground">
        <div class="text-5xl mb-4 opacity-20">❖</div>
        <p class="m-0">等待本体生成...</p>
      </div>
    </div>

    <!-- 底部图例 (Bottom Left) -->
    <div v-if="graphData && entityTypes.length" class="absolute bottom-6 left-6 bg-surface px-4 py-3 rounded-lg border border-border shadow-[0_4px_16px_rgba(0,0,0,0.06)] z-10">
      <span class="block text-[11px] font-semibold text-accent mb-2.5 uppercase tracking-wide">Entity Types</span>
      <div class="flex flex-wrap gap-x-4 gap-y-2.5 max-w-[320px]">
        <div class="flex items-center gap-1.5 text-xs text-secondary-foreground" v-for="type in entityTypes" :key="type.name">
          <span class="w-2.5 h-2.5 rounded-full shrink-0" :style="{ background: type.color }"></span>
          <span class="whitespace-nowrap">{{ type.name }}</span>
        </div>
      </div>
    </div>

    <!-- 显示边标签开关 -->
    <div v-if="graphData" class="absolute top-[60px] right-5 flex items-center gap-2.5 bg-surface px-3.5 py-2 rounded-[20px] border border-border shadow-[0_2px_8px_rgba(0,0,0,0.04)] z-10">
      <label class="relative inline-block w-10 h-[22px]">
        <input type="checkbox" v-model="showEdgeLabels" class="opacity-0 w-0 h-0 peer" />
        <span class="absolute cursor-pointer inset-0 bg-border rounded-[22px] transition-all duration-300 peer-checked:bg-accent"></span>
        <span class="absolute h-4 w-4 left-[3px] bottom-[3px] bg-surface rounded-full transition-all duration-300 peer-checked:translate-x-[18px]"></span>
      </label>
      <span class="text-xs text-secondary-foreground">Show Edge Labels</span>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick, computed } from 'vue'
import { select } from 'd3-selection'
import { forceSimulation, forceLink, forceManyBody, forceCenter, forceCollide, forceX, forceY } from 'd3-force'
import { zoom } from 'd3-zoom'
import { drag } from 'd3-drag'

// Resolve design tokens for D3 SVG rendering
const resolve = (varName) => getComputedStyle(document.documentElement).getPropertyValue(varName).trim()
const d3Colors = {
  text: () => resolve('--color-foreground') || '#1A1A2E',
  textSecondary: () => resolve('--color-text-secondary') || '#5C5A54',
  textMuted: () => resolve('--color-muted-foreground') || '#8B8680',
  surface: () => resolve('--color-surface') || '#FAFAF5',
  surfaceAlt: () => resolve('--color-surface-alt') || '#F2F0E8',
  border: () => resolve('--color-border') || '#E8E4DC',
  accent: () => resolve('--color-accent') || '#C9A959',
  success: () => resolve('--color-success') || '#4A7C59',
}

const props = defineProps({
  graphData: Object,
  loading: Boolean,
  currentPhase: Number,
  isSimulating: Boolean
})

const emit = defineEmits(['refresh', 'toggle-maximize'])

const graphContainer = ref(null)
const graphSvg = ref(null)
const selectedItem = ref(null)
const showEdgeLabels = ref(true) // 默认显示边标签
const expandedSelfLoops = ref(new Set()) // 展开的自环项
const showSimulationFinishedHint = ref(false) // 模拟结束后的提示
const wasSimulating = ref(false) // 追踪之前是否在模拟中

// 关闭模拟结束提示
const dismissFinishedHint = () => {
  showSimulationFinishedHint.value = false
}

// 监听 isSimulating 变化，检测模拟结束
watch(() => props.isSimulating, (newValue, oldValue) => {
  if (wasSimulating.value && !newValue) {
    // 从模拟中变为非模拟状态，显示结束提示
    showSimulationFinishedHint.value = true
  }
  wasSimulating.value = newValue
}, { immediate: true })

// 切换自环项展开/折叠状态
const toggleSelfLoop = (id) => {
  const newSet = new Set(expandedSelfLoops.value)
  if (newSet.has(id)) {
    newSet.delete(id)
  } else {
    newSet.add(id)
  }
  expandedSelfLoops.value = newSet
}

// 计算实体类型用于图例
const entityTypes = computed(() => {
  if (!props.graphData?.nodes) return []
  const typeMap = {}
  // 美观的颜色调色板
  const colors = ['#C9A959', '#5B7FA5', '#8B6B4A', '#6B8E6B', '#A55B5B', '#7B6B9E', '#5B8A8A', '#9E8B6B', '#6B7B5B', '#8A7B6B']

  props.graphData.nodes.forEach(node => {
    const type = node.labels?.find(l => l !== 'Entity') || 'Entity'
    if (!typeMap[type]) {
      typeMap[type] = { name: type, count: 0, color: colors[Object.keys(typeMap).length % colors.length] }
    }
    typeMap[type].count++
  })
  return Object.values(typeMap)
})

// 格式化时间
const formatDateTime = (dateStr) => {
  if (!dateStr) return ''
  try {
    const date = new Date(dateStr)
    return date.toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      hour12: true
    })
  } catch {
    return dateStr
  }
}

const closeDetailPanel = () => {
  selectedItem.value = null
  expandedSelfLoops.value = new Set() // 重置展开状态
}

let currentSimulation = null
let linkLabelsRef = null
let linkLabelBgRef = null

const renderGraph = () => {
  if (!graphSvg.value || !props.graphData) return

  // 停止之前的仿真
  if (currentSimulation) {
    currentSimulation.stop()
  }

  const container = graphContainer.value
  const width = container.clientWidth
  const height = container.clientHeight

  const svg = select(graphSvg.value)
    .attr('width', width)
    .attr('height', height)
    .attr('viewBox', `0 0 ${width} ${height}`)

  svg.selectAll('*').remove()

  const nodesData = props.graphData.nodes || []
  const edgesData = props.graphData.edges || []

  if (nodesData.length === 0) return

  // Prep data
  const nodeMap = {}
  nodesData.forEach(n => nodeMap[n.uuid] = n)

  const nodes = nodesData.map(n => ({
    id: n.uuid,
    name: n.name || 'Unnamed',
    type: n.labels?.find(l => l !== 'Entity') || 'Entity',
    rawData: n
  }))

  const nodeIds = new Set(nodes.map(n => n.id))

  // 处理边数据，计算同一对节点间的边数量和索引
  const edgePairCount = {}
  const selfLoopEdges = {} // 按节点分组的自环边
  const tempEdges = edgesData
    .filter(e => nodeIds.has(e.source_node_uuid) && nodeIds.has(e.target_node_uuid))

  // 统计每对节点之间的边数量，收集自环边
  tempEdges.forEach(e => {
    if (e.source_node_uuid === e.target_node_uuid) {
      // 自环 - 收集到数组中
      if (!selfLoopEdges[e.source_node_uuid]) {
        selfLoopEdges[e.source_node_uuid] = []
      }
      selfLoopEdges[e.source_node_uuid].push({
        ...e,
        source_name: nodeMap[e.source_node_uuid]?.name,
        target_name: nodeMap[e.target_node_uuid]?.name
      })
    } else {
      const pairKey = [e.source_node_uuid, e.target_node_uuid].sort().join('_')
      edgePairCount[pairKey] = (edgePairCount[pairKey] || 0) + 1
    }
  })

  // 记录当前处理到每对节点的第几条边
  const edgePairIndex = {}
  const processedSelfLoopNodes = new Set() // 已处理的自环节点

  const edges = []

  tempEdges.forEach(e => {
    const isSelfLoop = e.source_node_uuid === e.target_node_uuid

    if (isSelfLoop) {
      // 自环边 - 每个节点只添加一条合并的自环
      if (processedSelfLoopNodes.has(e.source_node_uuid)) {
        return // 已处理过，跳过
      }
      processedSelfLoopNodes.add(e.source_node_uuid)

      const allSelfLoops = selfLoopEdges[e.source_node_uuid]
      const nodeName = nodeMap[e.source_node_uuid]?.name || 'Unknown'

      edges.push({
        source: e.source_node_uuid,
        target: e.target_node_uuid,
        type: 'SELF_LOOP',
        name: `Self Relations (${allSelfLoops.length})`,
        curvature: 0,
        isSelfLoop: true,
        rawData: {
          isSelfLoopGroup: true,
          source_name: nodeName,
          target_name: nodeName,
          selfLoopCount: allSelfLoops.length,
          selfLoopEdges: allSelfLoops // 存储所有自环边的详细信息
        }
      })
      return
    }

    const pairKey = [e.source_node_uuid, e.target_node_uuid].sort().join('_')
    const totalCount = edgePairCount[pairKey]
    const currentIndex = edgePairIndex[pairKey] || 0
    edgePairIndex[pairKey] = currentIndex + 1

    // 判断边的方向是否与标准化方向一致（源UUID < 目标UUID）
    const isReversed = e.source_node_uuid > e.target_node_uuid

    // 计算曲率：多条边时分散开，单条边为直线
    let curvature = 0
    if (totalCount > 1) {
      const curvatureRange = Math.min(1.2, 0.6 + totalCount * 0.15)
      curvature = ((currentIndex / (totalCount - 1)) - 0.5) * curvatureRange * 2
      if (isReversed) {
        curvature = -curvature
      }
    }

    edges.push({
      source: e.source_node_uuid,
      target: e.target_node_uuid,
      type: e.fact_type || e.name || 'RELATED',
      name: e.name || e.fact_type || 'RELATED',
      curvature,
      isSelfLoop: false,
      pairIndex: currentIndex,
      pairTotal: totalCount,
      rawData: {
        ...e,
        source_name: nodeMap[e.source_node_uuid]?.name,
        target_name: nodeMap[e.target_node_uuid]?.name
      }
    })
  })

  // Color scale
  const colorMap = {}
  entityTypes.value.forEach(t => colorMap[t.name] = t.color)
  const getColor = (type) => colorMap[type] || d3Colors.textMuted()

  // Simulation - 根据边数量动态调整节点间距
  const simulation = forceSimulation(nodes)
    .force('link', forceLink(edges).id(d => d.id).distance(d => {
      const baseDistance = 150
      const edgeCount = d.pairTotal || 1
      return baseDistance + (edgeCount - 1) * 50
    }))
    .force('charge', forceManyBody().strength(-400))
    .force('center', forceCenter(width / 2, height / 2))
    .force('collide', forceCollide(50))
    .force('x', forceX(width / 2).strength(0.04))
    .force('y', forceY(height / 2).strength(0.04))

  currentSimulation = simulation

  const g = svg.append('g')

  // Zoom
  svg.call(zoom().extent([[0, 0], [width, height]]).scaleExtent([0.1, 4]).on('zoom', (event) => {
    g.attr('transform', event.transform)
  }))

  // Links - 使用 path 支持曲线
  const linkGroup = g.append('g').attr('class', 'links')

  // 计算曲线路径
  const getLinkPath = (d) => {
    const sx = d.source.x, sy = d.source.y
    const tx = d.target.x, ty = d.target.y

    if (d.isSelfLoop) {
      const loopRadius = 30
      const x1 = sx + 8
      const y1 = sy - 4
      const x2 = sx + 8
      const y2 = sy + 4
      return `M${x1},${y1} A${loopRadius},${loopRadius} 0 1,1 ${x2},${y2}`
    }

    if (d.curvature === 0) {
      return `M${sx},${sy} L${tx},${ty}`
    }

    const dx = tx - sx, dy = ty - sy
    const dist = Math.sqrt(dx * dx + dy * dy)
    const pairTotal = d.pairTotal || 1
    const offsetRatio = 0.25 + pairTotal * 0.05
    const baseOffset = Math.max(35, dist * offsetRatio)
    const offsetX = -dy / dist * d.curvature * baseOffset
    const offsetY = dx / dist * d.curvature * baseOffset
    const cx = (sx + tx) / 2 + offsetX
    const cy = (sy + ty) / 2 + offsetY

    return `M${sx},${sy} Q${cx},${cy} ${tx},${ty}`
  }

  // 计算曲线中点（用于标签定位）
  const getLinkMidpoint = (d) => {
    const sx = d.source.x, sy = d.source.y
    const tx = d.target.x, ty = d.target.y

    if (d.isSelfLoop) {
      return { x: sx + 70, y: sy }
    }

    if (d.curvature === 0) {
      return { x: (sx + tx) / 2, y: (sy + ty) / 2 }
    }

    const dx = tx - sx, dy = ty - sy
    const dist = Math.sqrt(dx * dx + dy * dy)
    const pairTotal = d.pairTotal || 1
    const offsetRatio = 0.25 + pairTotal * 0.05
    const baseOffset = Math.max(35, dist * offsetRatio)
    const offsetX = -dy / dist * d.curvature * baseOffset
    const offsetY = dx / dist * d.curvature * baseOffset
    const cx = (sx + tx) / 2 + offsetX
    const cy = (sy + ty) / 2 + offsetY

    const midX = 0.25 * sx + 0.5 * cx + 0.25 * tx
    const midY = 0.25 * sy + 0.5 * cy + 0.25 * ty

    return { x: midX, y: midY }
  }

  const link = linkGroup.selectAll('path')
    .data(edges)
    .enter().append('path')
    .attr('stroke', d3Colors.border())
    .attr('stroke-width', 1.5)
    .attr('fill', 'none')
    .style('cursor', 'pointer')
    .on('click', (event, d) => {
      event.stopPropagation()
      linkGroup.selectAll('path').attr('stroke', d3Colors.border()).attr('stroke-width', 1.5)
      linkLabelBg.attr('fill', d3Colors.surface())
      linkLabels.attr('fill', d3Colors.textSecondary())
      select(event.target).attr('stroke', d3Colors.accent()).attr('stroke-width', 3)

      selectedItem.value = {
        type: 'edge',
        data: d.rawData
      }
    })

  // Link labels background
  const linkLabelBg = linkGroup.selectAll('rect')
    .data(edges)
    .enter().append('rect')
    .attr('fill', d3Colors.surface())
    .attr('rx', 3)
    .attr('ry', 3)
    .style('cursor', 'pointer')
    .style('pointer-events', 'all')
    .style('display', showEdgeLabels.value ? 'block' : 'none')
    .on('click', (event, d) => {
      event.stopPropagation()
      linkGroup.selectAll('path').attr('stroke', d3Colors.border()).attr('stroke-width', 1.5)
      linkLabelBg.attr('fill', d3Colors.surface())
      linkLabels.attr('fill', d3Colors.textSecondary())
      link.filter(l => l === d).attr('stroke', d3Colors.accent()).attr('stroke-width', 3)
      select(event.target).attr('fill', 'rgba(201, 169, 89, 0.1)')

      selectedItem.value = {
        type: 'edge',
        data: d.rawData
      }
    })

  // Link labels
  const linkLabels = linkGroup.selectAll('text')
    .data(edges)
    .enter().append('text')
    .text(d => d.name)
    .attr('font-size', '9px')
    .attr('fill', d3Colors.textSecondary())
    .attr('text-anchor', 'middle')
    .attr('dominant-baseline', 'middle')
    .style('cursor', 'pointer')
    .style('pointer-events', 'all')
    .style('font-family', 'system-ui, sans-serif')
    .style('display', showEdgeLabels.value ? 'block' : 'none')
    .on('click', (event, d) => {
      event.stopPropagation()
      linkGroup.selectAll('path').attr('stroke', d3Colors.border()).attr('stroke-width', 1.5)
      linkLabelBg.attr('fill', d3Colors.surface())
      linkLabels.attr('fill', d3Colors.textSecondary())
      link.filter(l => l === d).attr('stroke', d3Colors.accent()).attr('stroke-width', 3)
      select(event.target).attr('fill', d3Colors.accent())

      selectedItem.value = {
        type: 'edge',
        data: d.rawData
      }
    })

  // 保存引用供外部控制显隐
  linkLabelsRef = linkLabels
  linkLabelBgRef = linkLabelBg

  // Nodes group
  const nodeGroup = g.append('g').attr('class', 'nodes')

  // Node circles
  const node = nodeGroup.selectAll('circle')
    .data(nodes)
    .enter().append('circle')
    .attr('r', 10)
    .attr('fill', d => getColor(d.type))
    .attr('stroke', d3Colors.surface())
    .attr('stroke-width', 2.5)
    .style('cursor', 'pointer')
    .call(drag()
      .on('start', (event, d) => {
        d.fx = d.x
        d.fy = d.y
        d._dragStartX = event.x
        d._dragStartY = event.y
        d._isDragging = false
      })
      .on('drag', (event, d) => {
        const dx = event.x - d._dragStartX
        const dy = event.y - d._dragStartY
        const distance = Math.sqrt(dx * dx + dy * dy)

        if (!d._isDragging && distance > 3) {
          d._isDragging = true
          simulation.alphaTarget(0.3).restart()
        }

        if (d._isDragging) {
          d.fx = event.x
          d.fy = event.y
        }
      })
      .on('end', (event, d) => {
        if (d._isDragging) {
          simulation.alphaTarget(0)
        }
        d.fx = null
        d.fy = null
        d._isDragging = false
      })
    )
    .on('click', (event, d) => {
      event.stopPropagation()
      node.attr('stroke', d3Colors.surface()).attr('stroke-width', 2.5)
      linkGroup.selectAll('path').attr('stroke', d3Colors.border()).attr('stroke-width', 1.5)
      select(event.target).attr('stroke', d3Colors.accent()).attr('stroke-width', 4)
      link.filter(l => l.source.id === d.id || l.target.id === d.id)
        .attr('stroke', d3Colors.accent())
        .attr('stroke-width', 2.5)

      selectedItem.value = {
        type: 'node',
        data: d.rawData,
        entityType: d.type,
        color: getColor(d.type)
      }
    })
    .on('mouseenter', (event, d) => {
      if (!selectedItem.value || selectedItem.value.data?.uuid !== d.rawData.uuid) {
        select(event.target).attr('stroke', d3Colors.text()).attr('stroke-width', 3)
      }
    })
    .on('mouseleave', (event, d) => {
      if (!selectedItem.value || selectedItem.value.data?.uuid !== d.rawData.uuid) {
        select(event.target).attr('stroke', d3Colors.surface()).attr('stroke-width', 2.5)
      }
    })

  // Node Labels
  const nodeLabels = nodeGroup.selectAll('text')
    .data(nodes)
    .enter().append('text')
    .text(d => d.name.length > 8 ? d.name.substring(0, 8) + '…' : d.name)
    .attr('font-size', '11px')
    .attr('fill', d3Colors.text())
    .attr('font-weight', '500')
    .attr('dx', 14)
    .attr('dy', 4)
    .style('pointer-events', 'none')
    .style('font-family', 'system-ui, sans-serif')

  simulation.on('tick', () => {
    link.attr('d', d => getLinkPath(d))

    linkLabels.each(function(d) {
      const mid = getLinkMidpoint(d)
      select(this)
        .attr('x', mid.x)
        .attr('y', mid.y)
        .attr('transform', '')
    })

    linkLabelBg.each(function(d, i) {
      const mid = getLinkMidpoint(d)
      const textEl = linkLabels.nodes()[i]
      const bbox = textEl.getBBox()
      select(this)
        .attr('x', mid.x - bbox.width / 2 - 4)
        .attr('y', mid.y - bbox.height / 2 - 2)
        .attr('width', bbox.width + 8)
        .attr('height', bbox.height + 4)
        .attr('transform', '')
    })

    node
      .attr('cx', d => d.x)
      .attr('cy', d => d.y)

    nodeLabels
      .attr('x', d => d.x)
      .attr('y', d => d.y)
  })

  // 点击空白处关闭详情面板
  svg.on('click', () => {
    selectedItem.value = null
    node.attr('stroke', d3Colors.surface()).attr('stroke-width', 2.5)
    linkGroup.selectAll('path').attr('stroke', d3Colors.border()).attr('stroke-width', 1.5)
    linkLabelBg.attr('fill', d3Colors.surface())
    linkLabels.attr('fill', d3Colors.textSecondary())
  })
}

watch(() => props.graphData, () => {
  nextTick(renderGraph)
}, { deep: true })

// 监听边标签显示开关
watch(showEdgeLabels, (newVal) => {
  if (linkLabelsRef) {
    linkLabelsRef.style('display', newVal ? 'block' : 'none')
  }
  if (linkLabelBgRef) {
    linkLabelBgRef.style('display', newVal ? 'block' : 'none')
  }
})

const handleResize = () => {
  nextTick(renderGraph)
}

onMounted(() => {
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  if (currentSimulation) {
    currentSimulation.stop()
  }
})
</script>

<style scoped>
@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
.animate-spin {
  animation: spin 1s linear infinite;
}
@keyframes breathe {
  0%, 100% { opacity: 0.7; transform: scale(1); filter: drop-shadow(0 0 2px rgba(76, 175, 80, 0.3)); }
  50% { opacity: 1; transform: scale(1.15); filter: drop-shadow(0 0 8px rgba(76, 175, 80, 0.6)); }
}
.animate-breathe {
  animation: breathe 2s ease-in-out infinite;
}
</style>
