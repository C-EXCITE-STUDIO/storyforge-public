<template>
  <div class="flex gap-5 h-[calc(100vh-160px)] pb-5">
    <!-- 左側畫布：時間線樹 -->
    <div class="flex-1 flex flex-col">
      <div class="flex justify-between items-center mb-2">
        <div class="flex gap-5">
          <div class="flex flex-col gap-0.5">
            <span class="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">STEP</span>
            <span class="text-sm font-semibold text-foreground font-mono">{{ currentRound }}<span class="text-[11px] text-muted-foreground font-normal">/{{ totalRounds }}</span></span>
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">EVENTS</span>
            <span class="text-sm font-semibold text-foreground font-mono">{{ timelineLength }}</span>
          </div>
          <div class="flex flex-col gap-0.5">
            <span class="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">ELAPSED</span>
            <span class="text-sm font-semibold text-foreground font-mono">{{ elapsedTime }}</span>
          </div>
          <div v-if="lastArchitectReasoning" class="flex flex-col gap-0.5 max-w-[300px]">
            <span class="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">ARCHITECT</span>
            <span class="text-[11px] text-secondary-foreground whitespace-nowrap overflow-hidden text-ellipsis max-w-[280px]">{{ lastArchitectReasoning }}</span>
          </div>
          <span class="text-sm font-semibold text-foreground font-mono ml-5">Session ID: {{ simulationId }}</span>
        </div>
        <div class="flex">
          <Button variant="outline" class="text-error border-error" @click="$emit('stop')">停止</Button>
        </div>
      </div>

      <TimelineTree
        v-if="treeData"
        :data="treeData"
        @node-click="(node) => $emit('node-click', node)"
      />
      <div v-else class="flex-1 flex items-center justify-center text-muted-foreground bg-surface-glass/80 rounded-xl border border-border">正在加載時間線...</div>
    </div>

    <!-- 右側面板：節點詳情與控制 -->
    <div class="w-[340px] flex flex-col overflow-y-auto p-4 bg-surface rounded-xl border border-border">
      <h4 class="text-[13px] font-semibold mb-2">節點詳情</h4>
      <div v-if="selectedNode">
        <div class="flex justify-between items-center py-1"><span class="text-[11px] text-muted-foreground">回合</span><span class="text-xs text-foreground font-mono">R{{ selectedNode.round || '-' }}</span></div>
        <div class="flex justify-between items-center py-1"><span class="text-[11px] text-muted-foreground">角色</span><span class="text-xs text-foreground">{{ selectedNode.character || '全局' }}</span></div>
        <div class="p-3 bg-surface-alt rounded-md text-[13px] max-h-[300px] overflow-y-auto mt-2">
          <p>{{ selectedNode.content || selectedNode.narrative || '無內容' }}</p>
        </div>

        <div class="mt-4">
          <Button class="w-full" @click="$emit('step')" :disabled="iterating">
            {{ iterating ? '生成中...' : '沿此節點推進 (Step)' }}
          </Button>
          <Button variant="outline" class="w-full mt-2" @click="$emit('toggle-causal')" :class="{ 'bg-accent/10 text-accent border-accent': showCausalGraph }">
            查看因果圖
          </Button>
        </div>
      </div>
      <div v-else class="text-muted-foreground text-center mt-4">
        請在左側點擊一個節點以查看詳情
      </div>

      <!-- Console log 移至底部 -->
      <h4 class="text-[13px] font-semibold mt-4 mb-2">控制台</h4>
      <div class="bg-black/85 backdrop-blur-[8px] border border-border-dark rounded-md p-3 h-[200px] overflow-y-auto font-mono text-[11px]" ref="logEl">
        <div v-for="(log, i) in logs" :key="i" class="flex gap-2.5 leading-relaxed border-b border-dotted border-white/5 pb-0.5 mb-0.5">
          <span class="text-blue-400/70 flex-shrink-0 font-mono">{{ log.time }}</span>
          <span :class="['break-all', log.type === 'error' ? 'text-error' : 'text-gray-300']">{{ log.msg }}</span>
        </div>
      </div>

      <!-- Causal Graph -->
      <CausalGraphPanel
        v-if="showCausalGraph && simulationId"
        :session-id="simulationId"
        :visible="showCausalGraph"
        class="mt-3"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import { Button } from '@/components/ui/button'
import TimelineTree from '../../components/TimelineTree.vue'
import CausalGraphPanel from '../../components/CausalGraphPanel.vue'

const props = defineProps({
  simulationId: String,
  currentRound: Number,
  totalRounds: Number,
  timelineLength: Number,
  elapsedTime: String,
  lastArchitectReasoning: String,
  treeData: Object,
  selectedNode: Object,
  iterating: Boolean,
  logs: Array,
  showCausalGraph: Boolean
})

defineEmits(['stop', 'node-click', 'step', 'toggle-causal'])

const logEl = ref(null)

// Auto-scroll logs
watch(() => props.logs, () => {
  nextTick(() => {
    if (logEl.value) {
      logEl.value.scrollTop = logEl.value.scrollHeight
    }
  })
}, { deep: true })
</script>
