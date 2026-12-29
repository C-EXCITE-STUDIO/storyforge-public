<template>
  <div class="relative w-full h-full flex flex-col">
    <!-- Toolbar -->
    <div class="h-[50px] bg-surface-glass border-b border-border flex items-center justify-between px-4 backdrop-blur-[10px]">
      <div class="flex items-center gap-3">
        <button @click="loadData" class="text-lg" title="刷新圖譜">⏳</button>
        <span class="text-sm text-muted-foreground">Session: {{ sessionId || 'None' }}</span>
      </div>
      <div>
        <button
          @click="handleBatchRun"
          class="bg-accent text-black border-none rounded-md px-4 py-1.5 text-sm font-semibold cursor-pointer transition-colors duration-200 hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed"
          :disabled="!sessionId"
        >
          🚀 批量推演 (Batch)
        </button>
      </div>
    </div>

    <!-- Main Canvas -->
    <div class="flex-1 bg-[var(--bg-dark)]" ref="canvasRef" @contextmenu.prevent="handleContextMenu">
      <svg ref="svgRef" class="w-full h-full"></svg>
    </div>

    <!-- Node Info Side Panel -->
    <div v-if="selectedNode" class="absolute right-5 top-[70px] bottom-5 w-[300px] bg-surface-glass backdrop-blur-[20px] border border-border rounded-xl flex flex-col z-[100]">
      <div class="p-4 border-b border-border flex justify-between items-center">
        <h4 class="m-0 text-sm font-semibold">事件詳情</h4>
        <button @click="selectedNode = null" class="text-lg text-muted-foreground hover:text-foreground transition-colors">×</button>
      </div>
      <div class="p-5">
        <div class="text-sm leading-relaxed mb-3">{{ selectedNode.event_summary }}</div>
        <div class="flex gap-3 text-xs text-muted-foreground mb-4">
          <span>回合: {{ selectedNode.round_num }}</span>
          <span>權重: {{ selectedNode.causal_weight }}</span>
        </div>
        <div class="mb-4">
          <span v-for="char in selectedNode.characters_involved" :key="char" class="inline-block px-2 py-0.5 bg-white/10 rounded-full text-[11px] mr-1 mb-1">
            {{ char }}
          </span>
        </div>
        <hr class="border-border" />
        <button
          @click="showWhatIfModal = true"
          class="w-full bg-accent text-black border-none rounded-md px-4 py-2 text-sm font-semibold cursor-pointer mt-4 transition-colors duration-200 hover:opacity-90"
        >
          🌱 建立 What-If 分支
        </button>
      </div>
    </div>

    <!-- What-If Modal -->
    <div v-if="showWhatIfModal" class="fixed inset-0 bg-black/70 flex items-center justify-center z-[2000]">
      <div class="bg-[var(--surface-dark)] border border-accent p-6 rounded-xl w-[400px]">
        <h3 class="text-accent mb-4 text-lg font-semibold m-0">創建 What-If 分支</h3>
        <p class="m-0 mb-4 text-secondary-foreground text-sm">如果在此節點發生了不同的事...</p>
        <textarea
          v-model="whatIfPremise"
          placeholder="例如：如果葉文潔沒有按通訊按鈕？"
          rows="4"
          class="w-full bg-black border border-border text-white p-3 rounded-md mb-4 resize-y"
        ></textarea>
        <div class="flex gap-3 justify-end">
          <button @click="showWhatIfModal = false" class="border border-border bg-transparent text-foreground rounded-md px-4 py-2 text-sm cursor-pointer transition-colors duration-200 hover:bg-surface-alt">取消</button>
          <button
            @click="submitWhatIf"
            class="bg-accent text-black border-none rounded-md px-4 py-2 text-sm font-semibold cursor-pointer transition-colors duration-200 hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed"
            :disabled="!whatIfPremise"
          >確定分支</button>
        </div>
      </div>
    </div>

    <!-- Context Menu -->
    <div v-if="showMenu" class="fixed bg-surface-glass backdrop-blur-[20px] border border-border rounded-md p-1 min-w-[150px] z-[1000]" :style="{ left: menuX + 'px', top: menuY + 'px' }">
      <div class="px-3 py-2 text-[13px] cursor-pointer rounded-sm transition-colors duration-200 hover:bg-surface-alt hover:text-accent" @click="showWhatIfModal = true; showMenu = false">🌱 創建 What-If</div>
      <div class="px-3 py-2 text-[13px] cursor-pointer rounded-sm transition-colors duration-200 hover:bg-surface-alt hover:text-accent" @click="showMenu = false">🔍 深度檢查</div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue';
import * as d3 from 'd3';
import { getCausalGraph, createWhatIf, runBatchSimulation } from '../../api/simulation';
import { useProjectStore } from '../../store/projectStore';

const colorScale = d3.scaleOrdinal(d3.schemeCategory10);

const props = defineProps({
  sessionId: String
});

const projectStore = useProjectStore();
const canvasRef = ref(null);
const svgRef = ref(null);
const selectedNode = ref(null);
const showWhatIfModal = ref(false);
const whatIfPremise = ref('');
const nodes = ref([]);
const links = ref([]);

// Context Menu State
const showMenu = ref(false);
const menuX = ref(0);
const menuY = ref(0);

let svg, g, simulation;

const loadData = async () => {
  if (!props.sessionId) return;
  try {
    const res = await getCausalGraph(props.sessionId);
    if (res.success) {
      nodes.value = res.data.nodes;
      links.value = res.data.edges;
      renderGraph();
    }
  } catch (err) {
    console.error('Failed to load causal graph', err);
  }
};

const renderGraph = () => {
  if (!svgRef.value) return;

  d3.select(svgRef.value).selectAll("*").remove();

  const width = canvasRef.value.clientWidth;
  const height = canvasRef.value.clientHeight;

  svg = d3.select(svgRef.value)
    .attr("width", "100%")
    .attr("height", "100%");

  g = svg.append("g");

  const zoom = d3.zoom()
    .scaleExtent([0.1, 4])
    .on("zoom", (event) => g.attr("transform", event.transform));

  svg.call(zoom);

  simulation = d3.forceSimulation(nodes.value)
    .force("link", d3.forceLink(links.value).id(d => d.id).distance(150))
    .force("charge", d3.forceManyBody().strength(-300))
    .force("center", d3.forceCenter(width / 2, height / 2));

  // Links
  const link = g.append("g")
    .selectAll("line")
    .data(links.value)
    .join("line")
    .attr("stroke", "var(--color-border)")
    .attr("stroke-opacity", 0.6)
    .attr("stroke-width", d => Math.sqrt(d.strength || 1) * 2);

  // Nodes
  const node = g.append("g")
    .selectAll("g")
    .data(nodes.value)
    .join("g")
    .attr("class", "node-group")
    .call(d3.drag()
      .on("start", dragstarted)
      .on("drag", dragged)
      .on("end", dragended))
    .on("click", (event, d) => {
      selectedNode.value = d;
      event.stopPropagation();
    });

  node.append("circle")
    .attr("r", 25)
    .attr("fill", d => {
        if (d.id === selectedNode.value?.id) return "var(--color-accent)";
        return colorScale(d.storyline_id || 'main');
    })
    .attr("stroke", d => d.storyline_id === projectStore.activeStorylineId ? "var(--color-accent)" : "#fff")
    .attr("stroke-width", d => d.storyline_id === projectStore.activeStorylineId ? 4 : 2);

  node.append("text")
    .attr("dy", 40)
    .attr("text-anchor", "middle")
    .attr("fill", "var(--color-foreground)")
    .attr("font-size", "10px")
    .text(d => d.event_summary.substring(0, 15) + "...");

  simulation.on("tick", () => {
    link
      .attr("x1", d => d.source.x)
      .attr("y1", d => d.source.y)
      .attr("x2", d => d.target.x)
      .attr("y2", d => d.target.y);

    node
      .attr("transform", d => `translate(${d.x},${d.y})`);
  });
};

function dragstarted(event, d) {
  if (!event.active) simulation.alphaTarget(0.3).restart();
  d.fx = d.x; d.fy = d.y;
}
function dragged(event, d) {
  d.fx = event.x; d.fy = event.y;
}
function dragended(event, d) {
  if (!event.active) simulation.alphaTarget(0);
  d.fx = null; d.fy = null;
}

const handleContextMenu = (e) => {
  menuX.value = e.clientX;
  menuY.value = e.clientY;
  showMenu.value = true;
};

const submitWhatIf = async () => {
  if (!selectedNode.value || !whatIfPremise.value) return;
  try {
    const res = await createWhatIf({
      session_id: props.sessionId,
      parent_round: selectedNode.value.round_num,
      branch_premise: whatIfPremise.value
    });
    if (res.success) {
      projectStore.addToast('What-If 分支已建立', 'success');
      showWhatIfModal.value = false;
      whatIfPremise.value = '';
      await loadData();
      if (props.sessionId) {
        await projectStore.loadTimelines(props.sessionId);
      }
    }
  } catch (err) {
    projectStore.addToast('建立分支失敗', 'error');
  }
};
const handleBatchRun = async () => {
  if (!props.sessionId) return;
  projectStore.addToast('正在執行批量敘事推演...', 'info');
  try {
    const res = await runBatchSimulation({
      session_id: props.sessionId,
      project_id: projectStore.projectId,
      total_rounds: 3
    });
    if (res.success) {
      projectStore.addToast('批量推演完成', 'success');
      await loadData();
    }
  } catch (err) {
    projectStore.addToast('批量推演失敗', 'error');
  }
};

onMounted(loadData);
watch(() => props.sessionId, loadData);
watch(() => projectStore.activeStorylineId, renderGraph);

// Close menu on click elsewhere
const handleClickOutside = () => { showMenu.value = false; };
onMounted(() => {
  window.addEventListener('click', handleClickOutside);
});
onUnmounted(() => {
  window.removeEventListener('click', handleClickOutside);
});
</script>
