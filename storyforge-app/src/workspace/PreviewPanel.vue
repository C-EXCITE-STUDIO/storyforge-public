<template>
  <div class="max-w-[780px] mx-auto py-8">
    <!-- Empty State -->
    <div v-if="!hasContent" class="text-center py-[100px] px-6">
      <BookOpen :size="48" class="text-muted-foreground mb-4 mx-auto" />
      <h3 class="font-display text-2xl mb-2">尚未生成內容</h3>
      <p class="text-secondary-foreground max-w-[420px] mx-auto">
        完成「構建世界」和「推演模擬」步驟後，這裡將展示完整的故事敘事閱讀視圖。
      </p>
    </div>

    <!-- Preview Content -->
    <template v-else>
      <!-- Title -->
      <header class="mb-10 pb-6 border-b border-border">
        <h1 class="font-display text-[36px] text-foreground">{{ title }}</h1>
        <p v-if="subtitle" class="text-secondary-foreground text-sm mt-[6px]">{{ subtitle }}</p>
        <div class="flex gap-4 mt-3 text-xs text-muted-foreground">
          <span v-if="profiles.length" class="font-mono">{{ profiles.length }} 角色</span>
          <span v-if="timeline.length" class="font-mono">{{ timeline.length }} 輪</span>
          <span v-if="report" class="font-mono">健康度 {{ report.score || '—' }}</span>
        </div>
      </header>

      <!-- Characters Section -->
      <section v-if="profiles.length" class="mb-12">
        <h2 class="font-display text-[22px] text-foreground mb-5 pb-2 border-b-2 border-accent inline-block">角色</h2>
        <div class="grid grid-cols-[repeat(auto-fill,minmax(340px,1fr))] gap-4">
          <div v-for="c in profiles" :key="c.name" class="bg-surface border border-border rounded-xl p-4">
            <div class="flex items-center gap-3 mb-[10px]">
              <span class="w-9 h-9 rounded-full bg-accent text-white flex items-center justify-center text-base font-semibold shrink-0">{{ c.name[0] }}</span>
              <div>
                <div class="text-[15px] font-semibold text-foreground">{{ c.name }}</div>
                <span class="text-xs text-muted-foreground">{{ c.role_in_story }}</span>
              </div>
            </div>
            <p v-if="c.backstory" class="text-[13px] leading-[1.7] text-secondary-foreground mb-[10px]">{{ c.backstory }}</p>
            <div v-if="c.traits?.length" class="flex gap-1 flex-wrap">
              <span v-for="t in c.traits" :key="t" class="text-[11px] px-2 py-[2px] rounded-full bg-[rgba(201,169,89,0.1)] text-accent">{{ t }}</span>
            </div>
          </div>
        </div>
      </section>

      <!-- Narrative Timeline -->
      <section v-if="timeline.length" class="mb-12">
        <h2 class="font-display text-[22px] text-foreground mb-5 pb-2 border-b-2 border-accent inline-block">敘事時間線</h2>
        <div class="narrative-flow relative pl-14">
          <div v-for="(entry, i) in timeline" :key="i" class="relative mb-7">
            <div class="absolute left-[-56px] top-0">
              <span class="inline-flex items-center justify-center w-9 h-9 rounded-full bg-accent text-white text-[11px] font-bold font-mono">R{{ entry.round || i + 1 }}</span>
            </div>
            <div class="bg-surface border border-border rounded-xl py-5 px-6">
              <p class="font-display text-[15px] leading-[1.9] text-foreground">{{ entry.content || entry.narrative || '' }}</p>
            </div>
          </div>
        </div>
      </section>

      <!-- Audit Summary (compact) -->
      <section v-if="report" class="mb-12">
        <h2 class="font-display text-[22px] text-foreground mb-5 pb-2 border-b-2 border-accent inline-block">敘事審計</h2>
        <div class="bg-surface border border-border rounded-xl py-5 px-6 flex flex-col gap-1">
          <div
            class="w-12 h-12 rounded-full border-[3px] flex items-center justify-center text-lg font-bold font-mono mb-2"
            :class="scoreClass"
          >
            {{ report.score || '—' }}
          </div>
          <p class="text-sm leading-[1.7] text-secondary-foreground">{{ report.summary }}</p>
          <div v-if="report.logic_gaps?.length" class="mt-3">
            <div class="text-xs font-semibold text-secondary-foreground mb-1">邏輯漏洞</div>
            <div v-for="(issue, i) in report.logic_gaps" :key="i" class="text-[13px] text-secondary-foreground py-[3px] flex items-center gap-2">
              <span class="w-[6px] h-[6px] rounded-full shrink-0" :class="severityClass(issue.severity)"></span>
              {{ issue.title }}
            </div>
          </div>
          <div v-if="report.emotion_breaks?.length" class="mt-3">
            <div class="text-xs font-semibold text-secondary-foreground mb-1">情感斷裂</div>
            <div v-for="(issue, i) in report.emotion_breaks" :key="i" class="text-[13px] text-secondary-foreground py-[3px] flex items-center gap-2">
              <span class="w-[6px] h-[6px] rounded-full shrink-0" :class="severityClass(issue.severity)"></span>
              {{ issue.title }}
            </div>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { BookOpen } from 'lucide-vue-next'

const props = defineProps({ projectData: Object, graphData: Object })

const profiles = computed(() => props.projectData?.profiles || [])
const timeline = computed(() => props.projectData?.timeline || [])
const report = computed(() => props.projectData?.audit_report || null)

const title = computed(() => props.projectData?.name || '未命名項目')
const subtitle = computed(() => props.projectData?.desc || '')

const hasContent = computed(() =>
  profiles.value.length > 0 || timeline.value.length > 0 || !!report.value
)

const scoreClass = computed(() => {
  const s = report.value?.score
  if (!s) return 'border-muted-foreground text-muted-foreground'
  if (s >= 80) return 'border-success text-success'
  if (s >= 50) return 'border-warning text-warning'
  return 'border-error text-error'
})

const severityClass = (s) => {
  if (s === 'HIGH' || s === 'critical') return 'bg-error'
  if (s === 'MEDIUM' || s === 'warning') return 'bg-warning'
  return 'bg-muted-foreground'
}
</script>

<style scoped>
/* Timeline vertical line - requires ::before pseudo-element */
.narrative-flow::before {
  content: '';
  position: absolute;
  left: -38px;
  top: 36px;
  bottom: 0;
  width: 2px;
  background: var(--border);
}
</style>
