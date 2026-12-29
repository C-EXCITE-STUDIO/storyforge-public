<template>
  <div class="flex flex-col h-full">
    <div class="flex justify-between items-center px-6 py-4 border-b border-border">
      <h2 class="font-display text-xl">Wikilink 關係圖</h2>
      <button class="px-3.5 py-1.5 bg-surface text-foreground border border-border rounded-md text-xs cursor-pointer hover:border-accent disabled:opacity-40 disabled:cursor-not-allowed transition-colors" @click="refreshGraph" :disabled="loading">
        {{ loading ? '載入中...' : '刷新' }}
      </button>
    </div>

    <div class="flex flex-1 overflow-hidden">
      <!-- SVG Canvas -->
      <div ref="svgContainer" class="flex-1 bg-surface overflow-hidden"></div>

      <!-- Sidebar: stats -->
      <aside class="w-60 border-l border-border p-4 overflow-y-auto bg-surface-glass/80">
        <h3 class="text-[13px] font-semibold mb-2">統計</h3>
        <div class="flex justify-between text-[13px] text-secondary-foreground py-1 border-b border-border">
          <span>文件數</span>
          <span class="font-mono">{{ nodes.length }}</span>
        </div>
        <div class="flex justify-between text-[13px] text-secondary-foreground py-1 border-b border-border">
          <span>連結數</span>
          <span class="font-mono">{{ links.length }}</span>
        </div>
        <div class="flex justify-between text-[13px] text-secondary-foreground py-1 border-b border-border">
          <span>孤立文件</span>
          <span class="font-mono">{{ orphanCount }}</span>
        </div>

        <h3 style="margin-top:16px" class="text-[13px] font-semibold mb-2">最多連結</h3>
        <div v-for="n in topLinked" :key="n.id" class="flex justify-between items-center py-1 text-xs">
          <span class="text-secondary-foreground overflow-hidden text-ellipsis whitespace-nowrap max-w-[160px]">{{ n.name }}</span>
          <span class="text-[10px] px-1.5 py-px bg-[rgba(201,169,89,0.12)] text-accent rounded-full font-mono">{{ n.linkCount }}</span>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'

const BASE_URL = (typeof window !== 'undefined' && window.__TAURI__)
  ? 'http://127.0.0.1:5001'
  : (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001')

const route = useRoute()
const projectId = computed(() => route.params.projectId)

const svgContainer = ref(null)
const loading = ref(false)
const nodes = ref([])
const links = ref([])

const orphanCount = computed(() => {
  const linked = new Set()
  links.value.forEach(l => {
    linked.add(l.source)
    linked.add(l.target)
  })
  return nodes.value.filter(n => !linked.has(n.id)).length
})

const topLinked = computed(() => {
  const count = {}
  links.value.forEach(l => {
    count[l.source] = (count[l.source] || 0) + 1
    count[l.target] = (count[l.target] || 0) + 1
  })
  return nodes.value
    .map(n => ({ ...n, linkCount: count[n.id] || 0 }))
    .sort((a, b) => b.linkCount - a.linkCount)
    .slice(0, 10)
})

async function refreshGraph() {
  if (!projectId.value) return
  loading.value = true
  try {
    const res = await fetch(`${BASE_URL}/api/vault/backlinks?project_id=${projectId.value}`)
    const json = await res.json()
    if (json.success) {
      buildGraph(json.data || [])
    }
  } catch (e) {
    console.error('[WikiGraph] 載入失敗:', e)
  } finally {
    loading.value = false
  }
}

function buildGraph(backlinks) {
  const nodeMap = new Map()
  const linkList = []

  for (const bl of backlinks) {
    if (!nodeMap.has(bl.source)) {
      nodeMap.set(bl.source, { id: bl.source, name: bl.source })
    }
    for (const target of (bl.targets || [])) {
      if (!nodeMap.has(target)) {
        nodeMap.set(target, { id: target, name: target })
      }
      linkList.push({ source: bl.source, target })
    }
  }

  nodes.value = Array.from(nodeMap.values())
  links.value = linkList

  nextTick(() => renderD3())
}

function renderD3() {
  if (!svgContainer.value || !nodes.value.length) return

  const container = svgContainer.value
  // Clear previous SVG safely
  while (container.firstChild) {
    container.removeChild(container.firstChild)
  }

  const width = container.clientWidth || 800
  const height = container.clientHeight || 500

  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('width', width)
  svg.setAttribute('height', height)
  svg.style.width = '100%'
  svg.style.height = '100%'
  container.appendChild(svg)

  const cx = width / 2
  const cy = height / 2
  const radius = Math.min(width, height) * 0.35
  const positioned = nodes.value.map((n, i) => ({
    ...n,
    x: cx + radius * Math.cos(2 * Math.PI * i / nodes.value.length),
    y: cy + radius * Math.sin(2 * Math.PI * i / nodes.value.length),
  }))

  const idMap = new Map(positioned.map(n => [n.id, n]))

  // Draw edges
  for (const link of links.value) {
    const s = idMap.get(typeof link.source === 'string' ? link.source : link.source.id)
    const t = idMap.get(typeof link.target === 'string' ? link.target : link.target.id)
    if (!s || !t) continue

    const line = document.createElementNS('http://www.w3.org/2000/svg', 'line')
    line.setAttribute('x1', s.x)
    line.setAttribute('y1', s.y)
    line.setAttribute('x2', t.x)
    line.setAttribute('y2', t.y)
    line.setAttribute('stroke', 'rgba(201,169,89,0.2)')
    line.setAttribute('stroke-width', '1')
    svg.appendChild(line)
  }

  // Draw nodes
  for (const node of positioned) {
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g')

    const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle')
    circle.setAttribute('cx', node.x)
    circle.setAttribute('cy', node.y)
    circle.setAttribute('r', '6')
    circle.setAttribute('fill', '#C9A959')
    circle.setAttribute('opacity', '0.7')
    g.appendChild(circle)

    const text = document.createElementNS('http://www.w3.org/2000/svg', 'text')
    text.setAttribute('x', node.x)
    text.setAttribute('y', node.y - 10)
    text.setAttribute('text-anchor', 'middle')
    text.setAttribute('fill', '#888')
    text.setAttribute('font-size', '10')
    text.textContent = node.name.replace('.md', '')
    g.appendChild(text)

    svg.appendChild(g)
  }
}

onMounted(() => {
  refreshGraph()
})
</script>
