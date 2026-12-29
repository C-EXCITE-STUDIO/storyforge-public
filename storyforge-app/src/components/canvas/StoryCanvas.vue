<template>
  <div class="w-full h-full relative rounded-xl overflow-hidden" @contextmenu.prevent="onContextMenu">
    <VueFlow
      v-model:nodes="flowNodes"
      v-model:edges="flowEdges"
      class="w-full h-full"
      :default-viewport="{ zoom: 0.8 }"
      :min-zoom="0.1"
      :max-zoom="4"
      fit-view-on-init
      @pane-click="closeContextMenu"
      @node-click="onNodeClick"
      @edge-click="onEdgeClick"
    >
      <Background pattern-color="rgba(255,255,255,0.05)" style="background: var(--color-background);" />
      <Controls position="bottom-right" />

      <!-- Register Custom Nodes -->
      <template #node-character="props">
        <NodeCharacter v-bind="props" />
      </template>
      <template #node-world-law="props">
        <NodeWorldLaw v-bind="props" />
      </template>
      <template #node-faction="props">
        <NodeFaction v-bind="props" />
      </template>
      <template #node-event="props">
        <NodeEvent v-bind="props" />
      </template>
      <template #node-generic="props">
        <NodeGeneric v-bind="props" />
      </template>
      <template #node-engine="props">
        <NodeEngine v-bind="props" />
      </template>
    </VueFlow>

    <!-- Context Menu -->
    <div v-if="contextMenu.show"
         class="fixed z-[1000] w-[180px] py-2 rounded-md shadow-lg backdrop-blur-xl border border-border bg-surface-glass"
         :style="{ top: contextMenu.y + 'px', left: contextMenu.x + 'px' }">
      <div class="px-4 py-2.5 text-[13px] text-foreground cursor-pointer transition-colors duration-200 hover:bg-surface-glass-hover hover:text-accent" @click="addNode('character')">👤 新增角色節點</div>
      <div class="px-4 py-2.5 text-[13px] text-foreground cursor-pointer transition-colors duration-200 hover:bg-surface-glass-hover hover:text-accent" @click="addNode('faction')">⚔ 新增勢力節點</div>
      <div class="px-4 py-2.5 text-[13px] text-foreground cursor-pointer transition-colors duration-200 hover:bg-surface-glass-hover hover:text-accent" @click="addNode('event')">◈ 新增事件節點</div>
      <div class="px-4 py-2.5 text-[13px] text-foreground cursor-pointer transition-colors duration-200 hover:bg-surface-glass-hover hover:text-accent" @click="addNode('world-law')">⚖️ 新增法則節點</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { VueFlow, useVueFlow } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'

// Custom node components
import NodeCharacter from './nodes/NodeCharacter.vue'
import NodeWorldLaw from './nodes/NodeWorldLaw.vue'
import NodeFaction from './nodes/NodeFaction.vue'
import NodeEvent from './nodes/NodeEvent.vue'
import NodeGeneric from './nodes/NodeGeneric.vue'
import NodeEngine from './nodes/NodeEngine.vue'

// CSS
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'

const props = defineProps({
  graphData: Object,
  factions: { type: Array, default: () => [] },
  events: { type: Array, default: () => [] },
  loading: Boolean,
  activeLayers: { type: Set, default: () => new Set(['graph', 'faction', 'timeline']) }
})

const emit = defineEmits(['node-selected', 'edge-selected'])

const { onConnect, addEdges, project } = useVueFlow()

// ===== Entity type → VueFlow node type mapping =====
const ENTITY_TYPE_MAP = {
  'Character': 'character',
  'AlliedCharacter': 'character',
  'character': 'character',
  'Faction': 'faction',
  'faction': 'faction',
  'Organization': 'faction',
  'Event': 'event',
  'event': 'event',
  'WorldLaw': 'world-law',
  'world-law': 'world-law',
  'world_law': 'world-law',
  'Rule': 'world-law',
  'Setting': 'generic',
  'Location': 'generic',
  'Item': 'generic',
  'StoryProp': 'generic',
  'story_prop': 'generic',
  'Person': 'character',
  'relationship': 'generic',
}

function getNodeType(entityType) {
  return ENTITY_TYPE_MAP[entityType] || 'generic'
}

// ===== Edge style by relationship type =====
function getEdgeStyle(relationshipType) {
  const type = (relationshipType || '').toUpperCase()
  // Alliance / positive
  if (['ALLIED_WITH', 'LOVES', 'PROTECTS', 'MENTORS', 'BELONGS_TO'].includes(type)) {
    return { stroke: '#4A7C59', labelBgStyle: { fill: 'rgba(74,124,89,0.1)' } }
  }
  // Hostile / negative
  if (['HATES', 'OPPOSES', 'BETRAYS', 'ENEMY_OF'].includes(type)) {
    return { stroke: '#A55B5B', labelBgStyle: { fill: 'rgba(165,91,91,0.1)' } }
  }
  // Causal / event
  if (['CAUSES', 'TRIGGERS', 'PARTICIPATES_IN'].includes(type)) {
    return { stroke: '#5B7FA5', labelBgStyle: { fill: 'rgba(91,127,165,0.1)' } }
  }
  // Default
  return { stroke: '#8B8680', labelBgStyle: { fill: 'rgba(139,134,128,0.1)' } }
}

// ===== Build VueFlow elements from data sources =====

// Auto-layout positions using a simple grid + offset strategy
function computePositions(nodes, edges) {
  const positions = {}
  const colWidth = 350
  const rowHeight = 200

  // Group nodes by type for organized layout
  const groups = {}
  nodes.forEach(n => {
    const type = getNodeType(n.type || n.entityType)
    if (!groups[type]) groups[type] = []
    groups[type].push(n)
  })

  const typeOrder = ['character', 'faction', 'event', 'world-law', 'generic']
  let col = 0
  typeOrder.forEach(type => {
    const group = groups[type]
    if (!group) return
    group.forEach((n, i) => {
      positions[n.uuid || n.id] = {
        x: col * colWidth + 80,
        y: i * rowHeight + 80
      }
    })
    if (group.length > 0) col++
  })

  return positions
}

// Transform all data sources into VueFlow nodes/edges
function buildFlowElements() {
  const nodes = []
  const edges = []

  // 1. Graph layer — knowledge graph entities
  if (props.activeLayers.has('graph') && props.graphData) {
    const graphNodes = props.graphData.nodes || []
    const graphEdges = props.graphData.edges || []
    const positions = computePositions(graphNodes, graphEdges)

    graphNodes.forEach(n => {
      const pos = positions[n.uuid] || { x: Math.random() * 600, y: Math.random() * 400 }
      nodes.push({
        id: n.uuid,
        type: getNodeType(n.type || (n.labels && n.labels.find(l => l !== 'Entity')) || ''),
        position: pos,
        data: {
          name: n.name || '未知',
          entityType: n.type || (n.labels && n.labels[0]) || 'Entity',
          description: n.description || '',
          attributes: n.attributes || {},
          rawData: n,
          layer: 'graph'
        }
      })
    })

    graphEdges.forEach(e => {
      const style = getEdgeStyle(e.name || e.relationship_type || e.fact_type)
      edges.push({
        id: e.uuid || `edge-${e.source_node_uuid}-${e.target_node_uuid}-${Math.random().toString(36).slice(2,6)}`,
        source: e.source_node_uuid,
        target: e.target_node_uuid,
        label: e.name || e.relationship_type || e.fact_type || '',
        animated: true,
        style: { stroke: style.stroke, strokeWidth: 1.5 },
        labelStyle: { fill: style.stroke, fontSize: '10px' },
        labelBgStyle: style.labelBgStyle,
        labelBgPadding: [4, 6],
        labelBgBorderRadius: 4,
        data: { rawData: e, layer: 'graph' }
      })
    })
  }

  // 2. Faction layer — inject faction nodes + member edges
  if (props.activeLayers.has('faction') && props.factions.length > 0) {
    const existingIds = new Set(nodes.map(n => n.id))

    props.factions.forEach((f, i) => {
      // Skip if already rendered as graph node
      if (existingIds.has(f.id)) return

      nodes.push({
        id: f.id,
        type: 'faction',
        position: { x: -400, y: i * 250 + 80 },
        data: {
          name: f.name,
          ideology: f.ideology,
          members: f.members || [],
          allies: f.allies || [],
          enemies: f.enemies || [],
          structure: f.structure,
          faction_status: f.faction_status,
          tech_level: f.tech_level,
          rawData: f,
          layer: 'faction'
        }
      })
    })

    // Faction-to-faction relationships (allies/enemies)
    props.factions.forEach(f => {
      const allyIds = f.allies || []
      const enemyIds = f.enemies || []
      allyIds.forEach(allyId => {
        edges.push({
          id: `faction-ally-${f.id}-${allyId}`,
          source: f.id,
          target: allyId,
          label: '同盟',
          style: { stroke: '#4A7C59', strokeWidth: 2, strokeDasharray: '5 5' },
          labelStyle: { fill: '#4A7C59', fontSize: '10px' },
          data: { layer: 'faction', type: 'alliance' }
        })
      })
      enemyIds.forEach(enemyId => {
        edges.push({
          id: `faction-enemy-${f.id}-${enemyId}`,
          source: f.id,
          target: enemyId,
          label: '敵對',
          style: { stroke: '#A55B5B', strokeWidth: 2, strokeDasharray: '5 5' },
          labelStyle: { fill: '#A55B5B', fontSize: '10px' },
          data: { layer: 'faction', type: 'hostile' }
        })
      })
    })
  }

  // 3. Timeline layer — inject event nodes + participation edges
  if (props.activeLayers.has('timeline') && props.events.length > 0) {
    const existingIds = new Set(nodes.map(n => n.id))

    props.events.forEach((e, i) => {
      if (existingIds.has(e.id)) return

      // Position: X by time order, Y by world_line
      const worldLineOffset = e.world_line_id === 'main' ? 0 : 500

      nodes.push({
        id: e.id,
        type: 'event',
        position: { x: i * 300 + 80, y: -350 + worldLineOffset },
        data: {
          title: e.title,
          event_time: e.event_time,
          description: e.description,
          participants: e.participants || [],
          status: e.status,
          causal_weight: e.causal_weight,
          world_line_id: e.world_line_id,
          rawData: e,
          layer: 'timeline'
        }
      })
    })

    // Connect events to participants (if they exist as nodes)
    props.events.forEach(e => {
      const participants = e.participants || []
      participants.forEach(pid => {
        if (existingIds.has(pid) || nodes.some(n => n.id === pid)) {
          edges.push({
            id: `event-part-${e.id}-${pid}`,
            source: e.id,
            target: pid,
            label: '參與',
            style: { stroke: '#5B7FA5', strokeWidth: 1, strokeDasharray: '3 3' },
            labelStyle: { fill: '#5B7FA5', fontSize: '9px' },
            data: { layer: 'timeline' }
          })
        }
      })
    })
  }

  return { nodes, edges }
}

// Reactive flow state
const flowNodes = ref([])
const flowEdges = ref([])

// Rebuild when data changes
watch(
  () => [props.graphData, props.factions, props.events, props.activeLayers],
  () => {
    const { nodes, edges } = buildFlowElements()
    flowNodes.value = nodes
    flowEdges.value = edges
  },
  { deep: true, immediate: true }
)

// Connect handler
onConnect((params) => {
  addEdges([{
    ...params,
    animated: true,
    style: { stroke: 'var(--color-accent)' }
  }])
})

// ===== Context Menu =====
const contextMenu = ref({ show: false, x: 0, y: 0 })

const onContextMenu = (event) => {
  contextMenu.value = {
    show: true,
    x: event.clientX,
    y: event.clientY
  }
}

const closeContextMenu = () => {
  contextMenu.value.show = false
}

// ===== Selection handlers =====
const onNodeClick = (event) => {
  closeContextMenu()
  const node = event.node
  if (node) {
    emit('node-selected', {
      type: 'node',
      nodeType: node.type,
      data: node.data
    })
  }
}

const onEdgeClick = (event) => {
  closeContextMenu()
  const edge = event.edge
  if (edge) {
    emit('edge-selected', {
      type: 'edge',
      data: edge.data
    })
  }
}

// ===== Add new node =====
const addNode = (type) => {
  const newId = `${type}-${Date.now()}`
  let data = {}

  if (type === 'character') {
    data = { name: '新角色', motive: '...', status: '正常', traits: [], layer: 'graph' }
  } else if (type === 'faction') {
    data = { name: '新勢力', ideology: '...', faction_status: '活躍', members: [], layer: 'faction' }
  } else if (type === 'event') {
    data = { title: '新事件', event_time: new Date().toISOString(), status: 'planned', participants: [], layer: 'timeline' }
  } else if (type === 'world-law') {
    data = { name: '新法則', content: '...', category: '通用', layer: 'graph' }
  }

  flowNodes.value.push({
    id: newId,
    type,
    position: { x: contextMenu.value.x - 250, y: contextMenu.value.y - 100 },
    data
  })

  closeContextMenu()
}
</script>

<style scoped>
/* Make default VueFlow controls blend with glassmorphism */
:deep(.vue-flow__controls) {
  background: var(--color-surface-glass);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  padding: 4px;
}

:deep(.vue-flow__controls-button) {
  background: transparent;
  border-bottom: 1px solid var(--color-border);
  color: var(--color-foreground);
}
:deep(.vue-flow__controls-button:last-child) {
  border-bottom: none;
}
:deep(.vue-flow__controls-button:hover) {
  background: var(--color-surface-glass);
  color: var(--color-accent);
}
</style>
