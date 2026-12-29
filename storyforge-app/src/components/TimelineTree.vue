<template>
  <div class="w-full h-full min-h-[400px] bg-surface-glass/80 rounded-xl border border-border" ref="container">
    <svg ref="svgRef"></svg>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onUnmounted } from 'vue';
import * as d3 from 'd3';

const props = defineProps({
  data: {
    type: Object,
    required: true,
    default: () => ({ name: 'Start', children: [] })
  }
});

const emit = defineEmits(['node-click']);

const container = ref(null);
const svgRef = ref(null);
let simulation;

// D3 繪圖邏輯 (簡化版 Tree Layout)
const drawChart = () => {
  if (!container.value || !svgRef.value || !props.data) return;

  const width = container.value.clientWidth;
  const height = container.value.clientHeight || 500;

  d3.select(svgRef.value).selectAll("*").remove();

  const svg = d3.select(svgRef.value)
    .attr("width", "100%")
    .attr("height", height)
    .call(d3.zoom().on("zoom", (event) => {
      svgGroup.attr("transform", event.transform);
    }));

  const svgGroup = svg.append("g")
    .attr("transform", "translate(40, 20)");

  const root = d3.hierarchy(props.data);
  const treeLayout = d3.tree().size([height - 40, width - 160]);
  treeLayout(root);

  // Links
  svgGroup.selectAll('.link')
    .data(root.links())
    .enter()
    .append('path')
    .attr('class', 'link')
    .attr('d', d3.linkHorizontal()
      .x(d => d.y)
      .y(d => d.x))
    .style("fill", "none")
    .style("stroke", "var(--color-border-dark)")
    .style("stroke-width", "2px");

  // Nodes
  const node = svgGroup.selectAll('.node')
    .data(root.descendants())
    .enter()
    .append('g')
    .attr('class', 'node')
    .attr('transform', d => `translate(${d.y},${d.x})`)
    .on('click', (event, d) => {
      emit('node-click', d.data);
    });

  node.append('circle')
    .attr('r', 8)
    .style('fill', 'var(--color-surface-alt)')
    .style('stroke', 'var(--color-accent)')
    .style('stroke-width', '2px')
    .style('cursor', 'pointer');

  node.append('text')
    .attr('dy', 3)
    .attr('x', d => d.children ? -12 : 12)
    .style('text-anchor', d => d.children ? 'end' : 'start')
    .style('fill', 'var(--color-foreground)')
    .style('font-size', '12px')
    .text(d => d.data.name);
};

onMounted(() => {
  drawChart();
  window.addEventListener('resize', drawChart);
});

watch(() => props.data, () => {
  drawChart();
}, { deep: true });

onUnmounted(() => {
  window.removeEventListener('resize', drawChart);
});
</script>
