<template>
  <div class="max-w-[1100px]">
    <!-- No report yet -->
    <Card v-if="!reportId && !generating" class="text-center py-12 px-6">
      <FileText :size="32" class="mb-3 text-muted-foreground" />
      <h3 class="font-display text-[22px] mb-2">敘事審計</h3>
      <p class="text-secondary-foreground max-w-[440px] mx-auto mb-3 text-[13px] leading-relaxed">
        完成敘事模擬後，系統將分析故事邏輯、情感弧線、角色一致性等維度，生成結構化審計報告。
      </p>
      <div v-if="canGenerate">
        <Button @click="generate" :disabled="generating">生成審計報告</Button>
      </div>
      <p v-else class="text-xs text-muted-foreground">請先完成敘事模擬步驟</p>
    </Card>

    <!-- Generating state -->
    <div v-else-if="generating" class="grid grid-cols-[1fr_300px] gap-5">
      <!-- Left: Report sections -->
      <div>
        <div class="flex justify-between items-center mb-4">
          <h3 class="font-display text-xl">報告生成中</h3>
          <span class="font-mono text-xs text-muted-foreground">
            {{ completedSections }}/{{ totalSections }} 章节
          </span>
        </div>

        <!-- Outline -->
        <div v-if="outline" class="mb-4">
          <Card v-for="(section, idx) in outline.sections" :key="idx"
            class="mb-2 px-4 py-3 cursor-pointer"
            :class="{
              'border-l-[3px] border-l-accent': currentSection === idx + 1,
              'border-l-[3px] border-l-success': generatedSections[idx + 1]
            }"
            @click="toggleSection(idx)"
          >
            <div class="flex items-center gap-2">
              <span class="font-mono text-[11px] text-muted-foreground w-6">{{ String(idx + 1).padStart(2, '0') }}</span>
              <span class="text-[13px] font-medium flex-1">{{ section.title }}</span>
              <CheckCircle v-if="generatedSections[idx + 1]" :size="13" class="text-success" />
              <span v-else-if="currentSection === idx + 1" class="pulse-dot"></span>
            </div>
            <div v-if="generatedSections[idx + 1] && !collapsedSections.has(idx)" class="section-body" v-html="renderMd(generatedSections[idx + 1])"></div>
          </Card>
        </div>

        <!-- Waiting for outline -->
        <Card v-else class="text-center py-10">
          <div class="pulse-ring mx-auto mb-3"></div>
          <span class="text-muted-foreground text-[13px]">正在規劃報告大綱...</span>
        </Card>
      </div>

      <!-- Right: Workflow timeline -->
      <div>
        <h4 class="text-[13px] font-semibold mb-2">工作流</h4>
        <Card class="p-3 mb-3">
          <div class="flex gap-4 text-[11px]">
            <div class="text-center">
              <div class="font-mono font-semibold text-accent">{{ completedSections }}</div>
              <div class="text-muted-foreground">已完成</div>
            </div>
            <div class="text-center">
              <div class="font-mono font-semibold">{{ formatElapsed }}</div>
              <div class="text-muted-foreground">已用時</div>
            </div>
            <div class="text-center">
              <div class="font-mono font-semibold">{{ agentLogs.length }}</div>
              <div class="text-muted-foreground">操作</div>
            </div>
          </div>
        </Card>

        <!-- Agent log feed -->
        <div class="max-h-[400px] overflow-y-auto">
          <TransitionGroup name="tl-item">
            <div v-for="(log, i) in agentLogs.slice(-30)" :key="log.timestamp || i" class="flex gap-2 mb-2 items-start">
              <div class="w-1.5 h-1.5 rounded-full mt-[5px] shrink-0"
                :class="{
                  'bg-accent': log.action === 'tool_call',
                  'bg-success': log.action === 'section_complete' || log.action === 'report_complete',
                  'bg-[#59A9C9]': log.action === 'tool_result',
                  'bg-muted-foreground': log.action !== 'tool_call' && log.action !== 'section_complete' && log.action !== 'report_complete' && log.action !== 'tool_result'
                }"></div>
              <div class="flex flex-col gap-0.5 text-xs min-w-0">
                <span class="text-foreground font-medium">{{ logLabel(log.action) }}</span>
                <div class="flex items-center gap-1">
                  <span v-if="log.section_title" class="text-accent text-[11px]">{{ log.section_title }}</span>
                  <span v-if="log.elapsed_seconds" class="font-mono text-[10px] text-muted-foreground">+{{ log.elapsed_seconds.toFixed(1) }}s</span>
                </div>
              </div>
            </div>
          </TransitionGroup>
          <div v-if="!agentLogs.length" class="text-muted-foreground text-xs text-center py-5">
            等待 Agent 活動...
          </div>
        </div>
      </div>
    </div>

    <!-- Completed report -->
    <div v-else-if="report">
      <!-- Summary banner -->
      <div class="info-banner bg-[rgba(201,169,89,0.08)] border border-[rgba(201,169,89,0.2)] rounded-xl px-5 py-4 mb-6">
        <div class="flex justify-between items-center">
          <div>
            <h3 class="font-mono text-accent text-[13px] font-semibold mb-1">AUDIT REPORT</h3>
            <p class="text-sm text-secondary-foreground">{{ report.summary }}</p>
          </div>
          <div class="text-center">
            <div class="w-14 h-14 rounded-full flex items-center justify-center text-xl font-bold font-mono border-[3px]"
              :class="{
                'border-success text-success': report.score >= 80,
                'border-warning text-warning': report.score >= 50 && report.score < 80,
                'border-error text-error': report.score < 50,
                'border-muted-foreground text-muted-foreground': !report.score
              }">
              <span>{{ report.score }}</span>
            </div>
            <div class="text-[11px] text-muted-foreground mt-1">敘事健康度</div>
          </div>
        </div>
      </div>

      <!-- Issue categories (Surgery Desk Layout) -->
      <div class="flex gap-5 mt-6 items-start">
        <!-- 左側：問題列表 -->
        <Card class="w-[300px] shrink-0 max-h-[600px] overflow-y-auto">
          <h4 class="text-[13px] font-semibold mb-3">審查發現清單</h4>
          <div v-for="cat in categories" :key="cat.name" class="mb-4">
            <div class="text-xs font-semibold text-muted-foreground flex items-center gap-1.5 mb-2">
              <component :is="cat.lucideIcon" :size="14" /> {{ cat.label }}
              <Badge :variant="cat.issues.length ? 'warning' : 'accent'" class="text-[9px] px-1.5 py-px ml-auto">{{ cat.issues.length }}</Badge>
            </div>
            <div v-if="cat.issues.length === 0" class="text-xs text-muted-foreground pl-4">無問題</div>
            <div
              v-for="(issue, i) in cat.issues" :key="i"
              class="px-3 py-2 rounded-md flex items-center gap-2 cursor-pointer transition-colors duration-150 mb-1"
              :class="selectedIssue === issue ? 'bg-[rgba(201,169,89,0.1)] border border-accent' : 'hover:bg-surface-alt'"
              @click="selectedIssue = issue"
            >
              <Badge :variant="severityVariant(issue.severity)" class="text-[9px] px-1.5 py-px">{{ issue.severity?.[0] || '?' }}</Badge>
              <span class="text-[13px] whitespace-nowrap overflow-hidden text-ellipsis">{{ issue.title }}</span>
            </div>
          </div>
        </Card>

        <!-- 右側：手術台 (高亮對比) -->
        <Card class="flex-1 min-h-[400px]">
          <div v-if="selectedIssue">
            <div class="flex justify-between items-center mb-3">
              <h3 class="text-sm font-semibold">{{ selectedIssue.title }}</h3>
              <Badge :variant="severityVariant(selectedIssue.severity)">{{ selectedIssue.severity }}</Badge>
            </div>

            <div class="flex flex-col gap-3">
              <div class="p-4 rounded-md border border-border bg-surface-alt">
                <div class="text-[11px] font-semibold uppercase mb-2 opacity-70">原設定 / 上下文</div>
                <p class="text-[13px] leading-relaxed text-foreground m-0">{{ selectedIssue.context || '系統檢測到衝突。' }}</p>
              </div>
              <div class="text-center text-xs text-error font-semibold">⚡ 衝突</div>
              <div class="p-4 rounded-md border border-[rgba(248,113,113,0.2)] bg-[rgba(248,113,113,0.05)]">
                <div class="text-[11px] font-semibold uppercase mb-2 opacity-70">模擬事件描述</div>
                <p class="text-[13px] leading-relaxed text-foreground m-0">{{ selectedIssue.desc }}</p>
              </div>
            </div>

            <div v-if="selectedIssue.suggestion" class="mt-4 p-4 rounded-md bg-[rgba(201,169,89,0.1)] border border-[rgba(201,169,89,0.3)]">
              <div class="text-[11px] font-semibold uppercase mb-2 text-accent opacity-100">💡 AI 修復建議</div>
              <p class="text-[13px] leading-relaxed text-foreground m-0">{{ selectedIssue.suggestion }}</p>
            </div>

            <div class="mt-4 flex gap-2">
              <Button @click="applyFix(selectedIssue)">採納建議並更新圖譜</Button>
              <Button variant="outline" @click="ignoreIssue(selectedIssue)">忽略此問題</Button>
            </div>
          </div>
          <div v-else class="flex items-center justify-center h-full min-h-[300px] text-muted-foreground text-sm">
            請從左側選擇一個問題進行審查
          </div>
        </Card>
      </div>

      <!-- Character consistency -->
      <div class="mt-6" v-if="report.character_consistency?.length">
        <h4 class="text-sm font-semibold mb-2.5">角色一致性</h4>
        <div class="flex gap-3 flex-wrap">
          <Card v-for="cc in report.character_consistency" :key="cc.name" class="flex-1 min-w-[160px] p-3 text-center">
            <span class="w-8 h-8 rounded-full bg-surface-alt flex items-center justify-center text-sm font-semibold mx-auto mb-1.5">{{ cc.name[0] }}</span>
            <div class="text-[13px] font-medium mb-1">{{ cc.name }}</div>
            <div class="h-1 bg-surface-alt rounded-sm">
              <div class="h-full rounded-sm" :style="{ width: cc.score + '%', background: cc.score > 70 ? 'var(--success)' : cc.score > 40 ? 'var(--warning)' : 'var(--error)' }"></div>
            </div>
            <div class="text-[11px] text-muted-foreground mt-0.5">{{ cc.score }}%</div>
          </Card>
        </div>
      </div>

      <!-- Emotional arc -->
      <div class="mt-6" v-if="report.emotional_arc">
        <h4 class="text-sm font-semibold mb-2.5">情感弧線</h4>
        <Card class="p-5">
          <div class="relative h-[120px] border-b border-border border-l border-border ml-6">
            <div v-for="(point, i) in report.emotional_arc" :key="i"
              class="absolute -translate-x-1/2 translate-y-1/2"
              :style="{ left: (i / (report.emotional_arc.length - 1) * 100) + '%', bottom: point.value + '%' }">
              <div class="w-2 h-2 rounded-full" :style="{ background: point.value > 60 ? 'var(--success)' : point.value > 30 ? 'var(--accent)' : 'var(--error)' }"></div>
              <span class="absolute top-3 left-1/2 -translate-x-1/2 text-[10px] text-muted-foreground whitespace-nowrap">{{ point.label }}</span>
            </div>
          </div>
        </Card>
      </div>

      <!-- Report sections (if generated) -->
      <div class="mt-6" v-if="report.sections?.length">
        <h4 class="text-sm font-semibold mb-2.5">詳細章節</h4>
        <Card v-for="(section, idx) in report.sections" :key="idx" class="mb-3 p-4">
          <div class="flex items-center gap-2 mb-2">
            <span class="font-mono text-xs text-muted-foreground">{{ String(idx + 1).padStart(2, '0') }}</span>
            <strong class="text-sm">{{ section.title }}</strong>
          </div>
          <div class="section-body" v-html="renderMd(section.content)"></div>
        </Card>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'
import { analyzeNarrative } from '../api/simulation'
import { generateReport, getReport, getAgentLog } from '../api/report'
import { FileText, ClipboardList, Brain, HeartCrack, User, Hourglass, CheckCircle } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const router = useRouter()
const store = useProjectStore()
const { projectData, projectId, auditReport: report } = storeToRefs(store)
const generating = ref(false)
const outline = ref(null)
const currentSection = ref(null)
const generatedSections = reactive({})
const collapsedSections = ref(new Set())
const agentLogs = ref([])
const startTime = ref(null)

let agentPollTimer = null
let consolePollTimer = null

const canGenerate = computed(() => !!projectData.value?.simulation_run || !!projectData.value?.report_id)

const totalSections = computed(() => outline.value?.sections?.length || 0)
const completedSections = computed(() => Object.keys(generatedSections).length)

const formatElapsed = computed(() => {
  if (!startTime.value) return '0:00'
  const diff = Math.floor((Date.now() - startTime.value) / 1000)
  const m = Math.floor(diff / 60)
  const s = diff % 60
  return `${m}:${String(s).padStart(2, '0')}`
})

const severityVariant = (s) => {
  if (s === 'HIGH' || s === 'critical') return 'error'
  if (s === 'MEDIUM' || s === 'warning') return 'warning'
  return 'muted'
}

const categories = computed(() => [
  { name: 'logic', label: '邏輯漏洞', lucideIcon: Brain, issues: report.value?.logic_gaps || [] },
  { name: 'emotion', label: '情感斷裂', lucideIcon: HeartCrack, issues: report.value?.emotion_breaks || [] },
  { name: 'consistency', label: '角色違和', lucideIcon: User, issues: report.value?.consistency_issues || [] },
  { name: 'pacing', label: '節奏問題', lucideIcon: Hourglass, issues: report.value?.pacing_issues || [] }
])

const reportId = ref(null);
const selectedIssue = ref(null);

const applyFix = (issue) => {
  // Mock API call to update graph
  alert(`已採納建議：${issue.suggestion}\n(此處將調用 API 更新圖譜節點)`);
  // Remove from list (simplified)
  ignoreIssue(issue);
}

const ignoreIssue = (issue) => {
  store.ignoreAuditIssue(issue);
  selectedIssue.value = null;
}

// Markdown renderer (basic)
const renderMd = (text) => {
  if (!text) return ''
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/### (.+)/g, '<h4>$1</h4>')
    .replace(/## (.+)/g, '<h3>$1</h3>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code>$1</code>')
    .replace(/^- (.+)$/gm, '<li>$1</li>')
    .replace(/\n{2,}/g, '</p><p>')
    .replace(/\n/g, '<br>')
}

// Section toggle
const toggleSection = (idx) => {
  if (!generatedSections[idx + 1]) return
  const s = new Set(collapsedSections.value)
  s.has(idx) ? s.delete(idx) : s.add(idx)
  collapsedSections.value = s
}

// Log helpers
const logLabel = (action) => {
  const labels = {
    report_start: '報告啟動', planning_start: '規劃開始', planning_complete: '規劃完成',
    section_start: '章節開始', section_complete: '章節完成', tool_call: '工具調用',
    tool_result: '工具結果', llm_response: 'LLM 回應', report_complete: '報告完成'
  }
  return labels[action] || action || '事件'
}

// Generate report
const generate = async () => {
  generating.value = true
  startTime.value = Date.now()
  agentLogs.value = []
  // console polling removed — backend has no /console-log endpoint
  outline.value = null

  try {
    // Try report API first
    let res
    try {
      res = await generateReport({
        project_id: projectId.value,
        simulation_id: projectData.value?.simulation_id
      })
      if (res.success && res.data?.report_id) {
        reportId.value = res.data.report_id
        startPolling()
        return
      }
    } catch { /* fallback */ }

    // Fallback to narrative analysis
    res = await analyzeNarrative({ project_id: projectId.value })
    if (res.success && res.data) {
      store.setAuditReport(res.data)
      generating.value = false
    } else {
      throw new Error(res.error || '生成失敗')
    }
  } catch (e) {
    console.warn('Report generation failed:', e)
    generating.value = false
  }
}

// Dual polling
const startPolling = () => {
  let agentLine = 0
  let consoleLine = 0

  agentPollTimer = setInterval(async () => {
    if (!reportId.value) return
    try {
      const res = await getAgentLog(reportId.value, agentLine)
      if (res.success && res.data?.lines) {
        res.data.lines.forEach(line => {
          try {
            const log = JSON.parse(line)
            agentLogs.value.push(log)
            processLog(log)
          } catch {
            agentLogs.value.push({ action: 'raw', message: line, timestamp: Date.now() })
          }
        })
        agentLine += res.data.lines.length
      }
    } catch { /* ignore */ }
  }, 2000)

  // Console-log endpoint does not exist on backend; poll removed
}

// Process incoming log to build report structure
const processLog = (log) => {
  if (log.action === 'planning_complete' && log.details?.outline) {
    outline.value = log.details.outline
  }
  if (log.action === 'section_start') {
    currentSection.value = log.section_index
  }
  if (log.action === 'section_complete' && log.details?.content) {
    generatedSections[log.section_index] = log.details.content
  }
  if (log.action === 'report_complete') {
    stopPolling()
    loadFullReport()
  }
}

const stopPolling = () => {
  if (agentPollTimer) { clearInterval(agentPollTimer); agentPollTimer = null }
  if (consolePollTimer) { clearInterval(consolePollTimer); consolePollTimer = null }
}

// Load completed report
const loadFullReport = async () => {
  if (!reportId.value) return
  try {
    const res = await getReport(reportId.value)
    if (res.success && res.data) {
      store.setAuditReport(res.data)
      generating.value = false
    }
  } catch { /* ignore */ }
}

// Load existing report
onMounted(async () => {
  if (projectData.value?.report_id) {
    reportId.value = projectData.value.report_id
    try {
      const res = await getReport(reportId.value)
      if (res.success && res.data) {
        store.setAuditReport(res.data)
      }
    } catch { /* no report yet */ }
  } else if (projectId.value) {
    try {
      const res = await analyzeNarrative({ project_id: projectId.value })
      if (res.success && res.data) {
        store.setAuditReport(res.data)
      }
    } catch { /* no analysis yet */ }
  }
})

onUnmounted(stopPolling)
</script>

<style scoped>
/* Deep styles for rendered markdown content */
.section-body {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--border);
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
}
.section-body :deep(h3) { font-size: 15px; font-weight: 600; color: var(--text); margin: 12px 0 6px; }
.section-body :deep(h4) { font-size: 14px; font-weight: 600; color: var(--text); margin: 10px 0 4px; }
.section-body :deep(strong) { color: var(--text); }
.section-body :deep(code) { font-family: var(--font-mono); font-size: 12px; background: var(--surface-alt); padding: 1px 4px; border-radius: 3px; }
.section-body :deep(li) { margin-left: 16px; margin-bottom: 2px; }

/* Pulse dot animation */
.pulse-dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  background: var(--accent);
  animation: pulse 1.5s infinite;
}
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

/* Pulse ring animation */
.pulse-ring {
  width: 28px; height: 28px;
  border-radius: 50%;
  border: 1px solid var(--border);
  animation: ripple 2s infinite;
}
@keyframes ripple {
  0% { transform: scale(0.8); opacity: 1; }
  100% { transform: scale(2.2); opacity: 0; }
}

/* Timeline animation */
.tl-item-enter-active { transition: all 0.4s ease-out; }
.tl-item-enter-from { opacity: 0; transform: translateY(12px); }
</style>
