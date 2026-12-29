<template>
  <div class="w-screen h-screen flex flex-col bg-[var(--bg-color)]">
    <!-- Top Control Bar -->
    <header class="h-[var(--topbar-h)] bg-surface-glass/80 backdrop-blur-[10px] border-b border-border flex items-center justify-between px-6 z-10">
      <div class="font-display text-accent text-lg font-semibold">StoryForge Canvas</div>
      <div class="flex gap-3">
        <Button variant="outline" size="sm" @click="loadGraphToCanvas">Load Graph</Button>
        <Button size="sm" @click="layoutNodes">Auto Layout</Button>
      </div>
    </header>

    <!-- Vue Flow Canvas -->
    <VueFlow
      v-model:nodes="nodes"
      v-model:edges="edges"
      :node-types="nodeTypes"
      :default-viewport="{ zoom: 1 }"
      :min-zoom="0.1"
      :max-zoom="4"
      fit-view-on-init
      class="flex-1"
    >
      <Background pattern-color="var(--color-border-dark)" gap="24" />
      <Controls />
    </VueFlow>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRoute } from 'vue-router';
import { useProjectStore } from '../store/projectStore';
import { VueFlow, useVueFlow } from '@vue-flow/core';
import { Background } from '@vue-flow/background';
import { Controls } from '@vue-flow/controls';
import { Button } from '@/components/ui/button';

// Import Custom Nodes
import CharacterNode from '../components/canvas/CharacterNode.vue';

const nodeTypes = {
  character: CharacterNode,
};

const route = useRoute();
const store = useProjectStore();
const { fitView } = useVueFlow();

const nodes = ref([]);
const edges = ref([]);

onMounted(() => {
  if (route.params.projectId) {
    store.loadProject(route.params.projectId);
  }
});

// Helper: Convert Backend Graph to Vue Flow Format
const loadGraphToCanvas = () => {
  const gData = store.graphData;
  if (!gData || !gData.nodes) return;

  const newNodes = [];
  const newEdges = [];

  gData.nodes.forEach((n, index) => {
    if (n.type === 'CHARACTER') {
      newNodes.push({
        id: n.id,
        type: 'character',
        position: { x: (index % 5) * 250, y: Math.floor(index / 5) * 150 }, // Initial grid layout
        data: {
          name: n.name,
          role: n.attributes?.occupation || 'Character',
          traits: n.attributes?.personality_traits || []
        }
      });
    }
  });

  gData.edges.forEach(e => {
    newEdges.push({
      id: `${e.source}-${e.target}`,
      source: e.source,
      target: e.target,
      label: e.relation_type,
      animated: true,
      style: { stroke: 'var(--color-accent)' }
    });
  });

  nodes.value = newNodes;
  edges.value = newEdges;

  setTimeout(() => fitView(), 100);
};

const layoutNodes = () => {
  // Simple layout logic or integrate dagre down the line
  loadGraphToCanvas();
};
</script>

<style scoped>
/* Override Vue Flow defaults to match StoryForge theme */
:deep(.vue-flow__background) {
  background-color: var(--bg-color);
}

:deep(.vue-flow__edge-path) {
  stroke-width: 2;
}

:deep(.vue-flow__edge-textbg) {
  fill: var(--surface-alt);
}

:deep(.vue-flow__edge-text) {
  fill: var(--text-secondary);
  font-size: 10px;
  font-family: var(--font-mono);
}
</style>
