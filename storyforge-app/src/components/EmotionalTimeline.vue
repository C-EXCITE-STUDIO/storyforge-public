<!-- frontend/src/components/EmotionalTimeline.vue -->
<template>
  <div class="w-full h-full relative" ref="container">
    <svg ref="svgRef" class="block"></svg>
    <!-- Tooltip -->
    <div v-if="tooltip.show" class="absolute pointer-events-none bg-surface border border-border rounded-md px-2.5 py-1 font-mono text-xs flex gap-2 items-center shadow-sm z-10" :style="{ left: tooltip.x + 'px', top: tooltip.y + 'px' }">
      <span class="font-semibold" :style="{ color: emotionColor(tooltip.emotion) }">
        {{ emotionLabel(tooltip.emotion) }}
      </span>
      <span class="text-muted-foreground">{{ tooltip.intensity.toFixed(2) }}</span>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onUnmounted, nextTick } from 'vue'
import * as d3 from 'd3'

const props = defineProps({
  trajectory: { type: Array, default: () => [] },
  userNodes: { type: Array, default: () => [] },
  totalChapters: { type: Number, default: 0 }
})

const emit = defineEmits(['node-click', 'node-drag'])

const container = ref(null)
const svgRef = ref(null)
const tooltip = ref({ show: false, x: 0, y: 0, emotion: '', intensity: 0 })

const emotions = [
  { value: 'neutral', label: '中性', color: '#8B8680' },
  { value: 'curiosity', label: '好奇', color: '#4A6B8A' },
  { value: 'dislocation', label: '錯位', color: '#B34A4A' },
  { value: 'suspension', label: '懸置', color: '#C8963E' },
  { value: 'recognition', label: '認知', color: '#C9A959' },
  { value: 'afterglow', label: '餘韻', color: '#4A7C59' },
]

function emotionColor(emotion) {
  return emotions.find(e => e.value === emotion)?.color || '#8B8680'
}

function emotionLabel(emotion) {
  return emotions.find(e => e.value === emotion)?.label || emotion
}

const margin = { top: 24, right: 24, bottom: 36, left: 44 }
const nodeRadius = 7

let resizeObserver = null

function drawChart() {
  if (!container.value || !svgRef.value) return

  const width = container.value.clientWidth
  const height = container.value.clientHeight || 280
  const innerW = width - margin.left - margin.right
  const innerH = height - margin.top - margin.bottom

  const svg = d3.select(svgRef.value)
  svg.selectAll('*').remove()

  svg.attr('width', width).attr('height', height)

  const g = svg.append('g')
    .attr('transform', `translate(${margin.left},${margin.top})`)

  const total = Math.max(props.totalChapters, 1)

  // Scales
  const xScale = d3.scaleLinear()
    .domain([0, total - 1])
    .range([0, innerW])

  const yScale = d3.scaleLinear()
    .domain([0, 1])
    .range([innerH, 0])

  // Axes
  g.append('g')
    .attr('transform', `translate(0,${innerH})`)
    .call(d3.axisBottom(xScale).ticks(Math.min(total, 20)).tickFormat(d => `Ch ${d + 1}`))
    .call(g => g.select('.domain').attr('stroke', 'var(--border, #ddd)'))
    .call(g => g.selectAll('.tick line').attr('stroke', 'var(--border, #ddd)'))
    .call(g => g.selectAll('.tick text').attr('fill', 'var(--text-muted, #999)').attr('font-size', '11px'))

  g.append('g')
    .call(d3.axisLeft(yScale).ticks(5).tickFormat(d3.format('.1f')))
    .call(g => g.select('.domain').attr('stroke', 'var(--border, #ddd)'))
    .call(g => g.selectAll('.tick line').attr('stroke', 'var(--border, #ddd)'))
    .call(g => g.selectAll('.tick text').attr('fill', 'var(--text-muted, #999)').attr('font-size', '11px'))

  // Grid lines
  g.append('g')
    .attr('class', 'grid')
    .call(d3.axisLeft(yScale).ticks(5).tickSize(-innerW).tickFormat(''))
    .call(g => g.select('.domain').remove())
    .call(g => g.selectAll('.tick line').attr('stroke', 'var(--border, #eee)').attr('stroke-dasharray', '2,3'))

  // Interpolated trajectory line
  const trajectory = props.trajectory || []
  if (trajectory.length > 1) {
    const line = d3.line()
      .x(d => xScale(d.chapter_index))
      .y(d => yScale(d.intensity))
      .curve(d3.curveMonotoneX)

    g.append('path')
      .datum(trajectory)
      .attr('fill', 'none')
      .attr('stroke', 'var(--border, #ccc)')
      .attr('stroke-width', 1.5)
      .attr('d', line)
  }

  // Trajectory dots (interpolated, smaller)
  if (trajectory.length > 0) {
    g.selectAll('.traj-dot')
      .data(trajectory)
      .enter()
      .append('circle')
      .attr('class', 'traj-dot')
      .attr('cx', d => xScale(d.chapter_index))
      .attr('cy', d => yScale(d.intensity))
      .attr('r', 3)
      .attr('fill', d => emotionColor(d.emotion))
      .attr('opacity', 0.35)
  }

  // User nodes (draggable)
  const userNodes = props.userNodes || []

  const drag = d3.drag()
    .on('start', function () {
      d3.select(this).attr('r', nodeRadius + 3).raise()
    })
    .on('drag', function (event, d) {
      // Only vertical drag (intensity)
      const newY = Math.max(0, Math.min(1, yScale.invert(event.y)))
      d3.select(this).attr('cy', yScale(newY))

      tooltip.value = {
        show: true,
        x: event.sourceEvent.offsetX + 12,
        y: event.sourceEvent.offsetY - 28,
        emotion: d.emotion,
        intensity: newY
      }
    })
    .on('end', function (event, d) {
      d3.select(this).attr('r', nodeRadius)
      tooltip.value.show = false

      const newIntensity = Math.max(0, Math.min(1, yScale.invert(event.y)))
      emit('node-drag', {
        ...d,
        intensity: Math.round(newIntensity * 100) / 100
      })
    })

  const nodes = g.selectAll('.user-node')
    .data(userNodes)
    .enter()
    .append('g')
    .attr('class', 'user-node')

  nodes.append('circle')
    .attr('cx', d => xScale(d.chapter_index))
    .attr('cy', d => yScale(d.intensity))
    .attr('r', nodeRadius)
    .attr('fill', d => emotionColor(d.emotion))
    .attr('stroke', '#fff')
    .attr('stroke-width', 2)
    .style('cursor', 'grab')
    .on('mouseenter', function (event, d) {
      d3.select(this).attr('r', nodeRadius + 2)
      const rect = container.value.getBoundingClientRect()
      tooltip.value = {
        show: true,
        x: event.clientX - rect.left + 12,
        y: event.clientY - rect.top - 28,
        emotion: d.emotion,
        intensity: d.intensity
      }
    })
    .on('mouseleave', function () {
      d3.select(this).attr('r', nodeRadius)
      tooltip.value.show = false
    })
    .on('click', function (event, d) {
      event.stopPropagation()
      emit('node-click', d)
    })
    .call(drag)

  // Click on empty area to create node
  g.append('rect')
    .attr('width', innerW)
    .attr('height', innerH)
    .attr('fill', 'transparent')
    .on('click', function (event) {
      const [mx, my] = d3.pointer(event)
      const chapterIndex = Math.round(xScale.invert(mx))
      const intensity = Math.round(yScale.invert(my) * 100) / 100

      if (chapterIndex >= 0 && chapterIndex < total && intensity >= 0 && intensity <= 1) {
        emit('node-click', {
          chapter_index: chapterIndex,
          emotion: 'neutral',
          intensity: Math.max(0, Math.min(1, intensity)),
          note: null,
          fugue_stage: '',
          is_new: true
        })
      }
    })
}

onMounted(() => {
  nextTick(drawChart)
  if (container.value) {
    resizeObserver = new ResizeObserver(() => {
      requestAnimationFrame(drawChart)
    })
    resizeObserver.observe(container.value)
  }
})

onUnmounted(() => {
  if (resizeObserver) resizeObserver.disconnect()
})

watch(() => [props.trajectory, props.userNodes, props.totalChapters], () => {
  nextTick(drawChart)
}, { deep: true })
</script>
