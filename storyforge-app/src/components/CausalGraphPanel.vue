<template>
  <div
    class="flex flex-col h-full border border-border rounded-xl bg-surface overflow-hidden"
    :class="{ 'bg-surface': isDark }"
  >
    <!-- Header -->
    <div class="flex items-center justify-between px-3 py-2 border-b border-border bg-surface-alt">
      <h3 class="font-display text-sm font-semibold text-foreground m-0">因果圖</h3>
      <div class="flex items-center gap-2">
        <span v-if="nodes.length" class="text-[11px] text-muted-foreground">
          {{ nodes.length }} 節點 / {{ edges.length }} 邊
        </span>
        <button
          class="text-[11px] px-2.5 py-1 border border-border rounded-sm bg-surface text-secondary-foreground cursor-pointer transition-all duration-200 hover:bg-surface-alt hover:border-[var(--color-border-dark)] disabled:opacity-50 disabled:cursor-not-allowed"
          @click="refreshGraph"
          :disabled="loading"
        >
          {{ loading ? '載入中...' : '刷新' }}
        </button>
      </div>
    </div>

    <!-- Legend -->
    <div v-if="edges.length" class="flex gap-3 px-3 py-1.5 border-b border-border flex-wrap">
      <span class="flex items-center gap-1 text-[10px] text-muted-foreground" v-for="(color, type) in causalTypeColors" :key="type">
        <span class="w-2 h-2 rounded-full inline-block" :style="{ background: color }"></span>
        {{ type }}
      </span>
    </div>

    <!-- SVG Container -->
    <div class="flex-1 relative min-h-[300px]" ref="graphContainer">
      <svg ref="graphSvg" width="100%" height="100%" class="block"></svg>
      <div v-if="loading" class="absolute inset-0 flex items-center justify-center text-muted-foreground text-[13px] gap-2">
        <span class="w-4 h-4 border-2 border-border border-t-accent rounded-full animate-spin"></span>
        載入因果圖...
      </div>
      <div v-else-if="!nodes.length" class="absolute inset-0 flex items-center justify-center text-muted-foreground text-[13px]">
        尚無因果數據
      </div>
    </div>

    <!-- Tooltip -->
    <div v-if="tooltip" class="absolute pointer-events-none max-w-[280px] px-2.5 py-2 bg-foreground text-surface rounded-sm text-[11px] leading-snug z-[100] shadow-md" :style="{ left: tooltip.x + 'px', top: tooltip.y + 'px' }">
      <div class="font-semibold mb-0.5">{{ tooltip.title }}</div>
      <div class="opacity-85" v-if="tooltip.body">{{ tooltip.body }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { getCausalGraph } from '../api/simulation'
import { select } from 'd3-selection'
import { forceSimulation, forceLink, forceManyBody, forceCenter, forceCollide, forceX, forceY } from 'd3-force'
import { zoom } from 'd3-zoom'
import { drag } from 'd3-drag'

const props = defineProps({
  sessionId: { type: String, required: true },
  visible: { type: Boolean, default: false }
})

const nodes = ref([])
const edges = ref([])
const loading = ref(false)
const tooltip = ref(null)
const graphContainer = ref(null)
const graphSvg = ref(null)

const isDark = ref(false)

// Causal type color mapping
const causalTypeColors = {
  DIRECT: '#C9A959',
  INDIRECT: '#4A6B8A',
  CONDITIONAL: '#C8963E',
  CATALYST: '#4A7C59',
  INHIBITING: '#B34A4A'
}

// Round color palette
const roundColors = [
  '#C9A959', '#5B7FA5', '#8B6B4A', '#6B8E6B', '#A55B5B',
  '#7B6B9E', '#5B8A8A', '#9E8B6B', '#6B7B5B', '#8A7B6B'
]

const resolve = (varName) =>
  getComputedStyle(document.documentElement).getPropertyValue(varName).trim()

let simulation = null
let resizeObserver = null

// Detect dark theme
function detectTheme() {
  isDark.value = document.documentElement.getAttribute('data-theme') === 'dark'
}

async function fetchData() {
  if (!props.sessionId) return
  loading.value = true
  try {
    const res = await getCausalGraph(props.sessionId)
    if (res.data?.success) {
      nodes.value = res.data.data.nodes || []
      edges.value = res.data.data.edges || []
      await nextTick()
      renderGraph()
    }
  } catch (e) {
    console.warn('CausalGraph fetch failed:', e)
  } finally {
    loading.value = false
  }
}

function refreshGraph() {
  fetchData()
}

function renderGraph() {
  if (!graphSvg.value || !graphContainer.value) return

  detectTheme()

  const svg = select(graphSvg.value)
  svg.selectAll('*').remove()

  if (!nodes.value.length) return

  const container = graphContainer.value
  const width = container.clientWidth || 600
  const height = container.clientHeight || 400

  // Build node data with round-based Y positioning
  const maxRound = Math.max(...nodes.value.map(n => n.round_num || 1), 1)
  const roundGap = height / (maxRound + 1)

  const nodeData = nodes.value.map(n => ({
    id: n.id,
    event_summary: n.event_summary,
    round_num: n.round_num,
    causal_weight: n.causal_weight || 1.0,
    characters_involved: n.characters_involved || [],
    source_type: n.source_type
  }))

  // Build edge data
  const nodeMap = new Map(nodeData.map(n => [n.id, n]))
  const edgeData = edges.value.filter(e => nodeMap.has(e.source_id) && nodeMap.has(e.target_id)).map(e => ({
    source: e.source_id,
    target: e.target_id,
    causal_type: e.causal_type,
    strength: e.strength || 0.5,
    confidence: e.confidence || 0.8,
    description: e.description,
    mechanism: e.mechanism,
    crosses_storyline: e.crosses_storyline
  }))

  // Create group
  const g = svg.append('g').attr('class', 'causal-graph-root')

  // Zoom
  const zoomBehavior = zoom()
    .scaleExtent([0.2, 3])
    .on('zoom', (event) => {
      g.attr('transform', event.transform)
    })
  svg.call(zoomBehavior)

  // Arrow markers per causal type
  Object.entries(causalTypeColors).forEach(([type, color]) => {
    svg.append('defs').append('marker')
      .attr('id', `arrow-${type}`)
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 20)
      .attr('refY', 0)
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .attr('orient', 'auto')
      .append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', color)
  })

  // Force simulation
  const linkForce = forceLink(edgeData).id(d => d.id).distance(80)

  simulation = forceSimulation(nodeData)
    .force('link', linkForce)
    .force('charge', forceManyBody().strength(-200))
    .force('center', forceCenter(width / 2, height / 2))
    .force('collide', forceCollide().radius(30))
    .force('y', forceY().y(d => (d.round_num || 1) * roundGap).strength(0.8))
    .force('x', forceX().x(width / 2).strength(0.1))

  // Draw edges
  const link = g.append('g').attr('class', 'causal-edges')
    .selectAll('line')
    .data(edgeData)
    .enter().append('line')
    .attr('stroke', d => causalTypeColors[d.causal_type] || '#8B8680')
    .attr('stroke-width', d => 1 + (d.strength || 0.5) * 3)
    .attr('stroke-dasharray', d => d.crosses_storyline ? '6,3' : null)
    .attr('marker-end', d => `url(#arrow-${d.causal_type || 'DIRECT'})`)
    .attr('opacity', 0.7)
    .on('mouseover', (event, d) => {
      const rect = container.getBoundingClientRect()
      tooltip.value = {
        x: event.clientX - rect.left,
        y: event.clientY - rect.top - 60,
        title: `${d.causal_type} (${(d.strength * 100).toFixed(0)}%)`,
        body: d.description || ''
      }
    })
    .on('mouseout', () => { tooltip.value = null })

  // Draw nodes
  const node = g.append('g').attr('class', 'causal-nodes')
    .selectAll('g')
    .data(nodeData)
    .enter().append('g')
    .attr('cursor', 'grab')
    .call(drag()
      .on('start', (event, d) => {
        if (!event.active) simulation.alphaTarget(0.3).restart()
        d.fx = d.x
        d.fy = d.y
      })
      .on('drag', (event, d) => {
        d.fx = event.x
        d.fy = event.y
      })
      .on('end', (event, d) => {
        if (!event.active) simulation.alphaTarget(0)
        d.fx = null
        d.fy = null
      })
    )

  // Node circles
  const textColor = resolve('--color-foreground') || '#1A1A2E'
  const surfaceColor = resolve('--color-surface') || '#FAFAF5'
  const borderColor = resolve('--color-border') || '#E8E4DC'

  node.append('circle')
    .attr('r', d => 8 + (d.causal_weight || 1) * 8)
    .attr('fill', d => roundColors[(d.round_num - 1) % roundColors.length])
    .attr('fill-opacity', 0.2)
    .attr('stroke', d => roundColors[(d.round_num - 1) % roundColors.length])
    .attr('stroke-width', 2)

  // Node labels
  node.append('text')
    .text(d => {
      const s = d.event_summary || ''
      return s.length > 12 ? s.slice(0, 12) + '...' : s
    })
    .attr('dy', -16)
    .attr('text-anchor', 'middle')
    .attr('font-size', '10px')
    .attr('font-family', resolve('--font-body') || 'sans-serif')
    .attr('fill', textColor)

  // Round badges
  node.append('text')
    .text(d => `R${d.round_num}`)
    .attr('dy', 4)
    .attr('text-anchor', 'middle')
    .attr('font-size', '9px')
    .attr('font-weight', '600')
    .attr('fill', textColor)

  // Hover interactions
  node.on('mouseover', (event, d) => {
    const rect = container.getBoundingClientRect()
    const chars = (d.characters_involved || []).join(', ')
    tooltip.value = {
      x: event.clientX - rect.left,
      y: event.clientY - rect.top - 80,
      title: d.event_summary || d.id,
      body: `輪次: ${d.round_num}${chars ? ' | 角色: ' + chars : ''}`
    }
  })
  node.on('mouseout', () => { tooltip.value = null })

  // Tick
  simulation.on('tick', () => {
    link
      .attr('x1', d => d.source.x)
      .attr('y1', d => d.source.y)
      .attr('x2', d => d.target.x)
      .attr('y2', d => d.target.y)

    node.attr('transform', d => `translate(${d.x},${d.y})`)
  })

  // Fit to view
  svg.call(zoomBehavior.transform, zoomBehavior.transformIdentity)
}

// Resize handling
function setupResize() {
  if (!graphContainer.value) return
  resizeObserver = new ResizeObserver(() => {
    if (nodes.value.length) renderGraph()
  })
  resizeObserver.observe(graphContainer.value)
}

// Watchers
watch(() => props.visible, (v) => {
  if (v) fetchData()
})

watch(() => props.sessionId, () => {
  if (props.visible) fetchData()
})

onMounted(() => {
  setupResize()
  if (props.visible && props.sessionId) fetchData()
  // Watch for theme changes
  const observer = new MutationObserver(() => detectTheme())
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  onBeforeUnmount(() => observer.disconnect())
})

onBeforeUnmount(() => {
  if (simulation) simulation.stop()
  if (resizeObserver) resizeObserver.disconnect()
})

defineExpose({ refreshGraph })
</script>

<style scoped>
@keyframes causal-spin {
  to { transform: rotate(360deg); }
}
.animate-spin {
  animation: causal-spin 0.8s linear infinite;
}
</style>
