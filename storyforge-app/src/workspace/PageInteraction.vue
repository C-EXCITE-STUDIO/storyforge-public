<template>
  <div class="max-w-[1100px]">
    <Card class="p-0 overflow-hidden">
      <!-- Top bar -->
      <div class="flex justify-between items-center px-5 py-3 border-b border-border bg-surface">
        <div class="flex items-center gap-3">
          <MessageSquare :size="20" class="text-accent" />
          <div>
            <h3 class="font-display text-lg m-0">深度互動</h3>
            <p class="text-[11px] text-muted-foreground m-0">與敘事分析師或故事角色對話</p>
          </div>
        </div>
        <div class="flex gap-1.5">
          <button class="px-3 py-1.5 rounded-full text-xs text-muted-foreground transition-all duration-150 flex items-center gap-1 hover:text-foreground"
            :class="{ 'bg-surface-alt text-foreground font-medium': activeTab === 'chat' && chatTarget === 'auditor' }"
            @click="selectAuditor">分析師對話</button>
          <button class="px-3 py-1.5 rounded-full text-xs text-muted-foreground transition-all duration-150 flex items-center gap-1 hover:text-foreground"
            :class="{ 'bg-surface-alt text-foreground font-medium': activeTab === 'chat' && chatTarget === 'character' }"
            @click="toggleCharDropdown">
            角色對話
            <span class="text-[10px]">{{ showCharDropdown ? '▲' : '▼' }}</span>
          </button>
          <button class="px-3 py-1.5 rounded-full text-xs text-muted-foreground transition-all duration-150 flex items-center gap-1 hover:text-foreground"
            :class="{ 'bg-surface-alt text-foreground font-medium': activeTab === 'survey' }"
            @click="activeTab = 'survey'">批量採訪</button>
        </div>
      </div>

      <!-- Character dropdown -->
      <div v-if="showCharDropdown && characters.length"
        class="absolute right-5 top-[60px] w-[260px] bg-surface border border-border rounded-md shadow-[0_8px_24px_rgba(0,0,0,0.12)] z-50 max-h-[300px] overflow-y-auto p-1">
        <div v-for="(ch, i) in characters" :key="i"
          class="flex items-center gap-2.5 px-3 py-2 rounded-md cursor-pointer transition-colors duration-100 hover:bg-surface-alt"
          @click="selectCharacter(ch, i)">
          <span class="w-6 h-6 rounded-full bg-surface-alt border border-border flex items-center justify-center text-[11px] font-semibold text-accent shrink-0">{{ (ch.name || 'A')[0] }}</span>
          <div>
            <div class="text-[13px] font-medium">{{ ch.name || ch }}</div>
            <div class="text-[11px] text-muted-foreground">{{ ch.role || ch.occupation || '' }}</div>
          </div>
        </div>
      </div>

      <!-- Chat area -->
      <div v-if="activeTab === 'chat'" class="flex flex-col h-[500px]">
        <!-- Target info -->
        <div class="flex items-center gap-2.5 px-5 py-2.5 border-b border-border bg-surface-alt">
          <span class="w-7 h-7 rounded-full bg-surface-alt border border-border flex items-center justify-center text-[13px] font-semibold text-accent shrink-0">
            {{ chatTarget === 'auditor' ? 'A' : (selectedChar?.name || 'C')[0] }}
          </span>
          <div>
            <div class="text-[13px] font-semibold">{{ chatTarget === 'auditor' ? '敘事分析師' : (selectedChar?.name || '選擇角色') }}</div>
            <div class="text-[11px] text-muted-foreground">
              {{ chatTarget === 'auditor' ? '掌握完整故事圖譜，可深入分析敘事結構' : (selectedChar?.backstory || selectedChar?.role || '') }}
            </div>
          </div>
        </div>

        <!-- Messages -->
        <div class="flex-1 overflow-y-auto px-5 py-4" ref="messagesEl">
          <div v-if="chatHistory.length === 0" class="flex items-center justify-center h-full">
            <p class="text-muted-foreground text-[13px]">
              {{ chatTarget === 'auditor' ? '向敘事分析師提問，深入了解故事結構與問題' : '選擇一個角色開始對話' }}
            </p>
          </div>
          <div v-for="(msg, i) in chatHistory" :key="i"
            class="flex gap-2.5 mb-4"
            :class="msg.role === 'user' ? 'flex-row-reverse' : ''">
            <div class="w-7 h-7 rounded-full flex items-center justify-center text-[11px] font-semibold shrink-0"
              :class="msg.role === 'user' ? 'bg-accent text-white' : 'bg-surface-alt text-accent border border-border'">
              {{ msg.role === 'user' ? '你' : (chatTarget === 'auditor' ? 'A' : (selectedChar?.name || '?')[0]) }}
            </div>
            <div class="max-w-[75%] min-w-0"
              :class="msg.role === 'user' ? 'text-right' : ''">
              <div class="flex items-center gap-1.5 mb-0.5 text-[11px]"
                :class="msg.role === 'user' ? 'justify-end' : ''">
                <span class="font-medium text-foreground">{{ msg.role === 'user' ? '你' : (chatTarget === 'auditor' ? '分析師' : selectedChar?.name || '角色') }}</span>
                <span class="text-muted-foreground">{{ formatTime(msg.timestamp) }}</span>
              </div>
              <div class="text-[13px] leading-relaxed text-secondary-foreground px-3 py-2 rounded-md bg-surface-alt break-words"
                :class="msg.role === 'user' ? 'bg-[rgba(201,169,89,0.1)]' : ''"
                v-html="renderMd(msg.content)"></div>
            </div>
          </div>
          <div v-if="sending" class="flex gap-2.5 mb-4">
            <div class="w-7 h-7 rounded-full flex items-center justify-center text-[11px] font-semibold shrink-0 bg-surface-alt text-accent border border-border">
              {{ chatTarget === 'auditor' ? 'A' : (selectedChar?.name || '?')[0] }}
            </div>
            <div class="max-w-[75%] min-w-0">
              <div class="typing-dots flex gap-1 p-3">
                <span></span><span></span><span></span>
              </div>
            </div>
          </div>
        </div>

        <!-- Input -->
        <div class="flex gap-2 px-5 py-3 border-t border-border bg-surface">
          <textarea
            v-model="chatInput"
            placeholder="輸入訊息..."
            @keydown.enter.exact.prevent="sendMsg"
            :disabled="sending || (chatTarget === 'character' && !selectedChar)"
            rows="1"
            class="flex-1 px-3 py-2 border border-border rounded-md bg-surface text-foreground text-[13px] font-[inherit] resize-none focus:outline-none focus:border-accent"
          ></textarea>
          <Button size="sm" @click="sendMsg" :disabled="!chatInput.trim() || sending">
            發送
          </Button>
        </div>
      </div>

      <!-- Survey area -->
      <div v-if="activeTab === 'survey'">
        <div class="p-5">
          <h4 class="text-[15px] font-semibold mb-3">批量角色採訪</h4>
          <p class="text-[13px] text-secondary-foreground mb-4">
            向多個角色同時發送問題，收集不同視角的回應。
          </p>

          <!-- Character selection -->
          <div class="mb-4">
            <div class="text-xs font-medium text-muted-foreground mb-2">選擇採訪對象</div>
            <div class="flex gap-1.5 flex-wrap">
              <label v-for="(ch, i) in characters" :key="i"
                class="px-3 py-1 rounded-full border text-xs cursor-pointer transition-all duration-150 text-secondary-foreground select-none"
                :class="selectedChars.has(i) ? 'bg-[rgba(201,169,89,0.1)] border-accent text-accent font-medium' : 'border-border hover:border-accent'">
                <input type="checkbox" :checked="selectedChars.has(i)" @change="toggleChar(i)" class="hidden" />
                {{ ch.name || ch }}
              </label>
            </div>
          </div>

          <!-- Question input -->
          <div class="mb-4">
            <div class="text-xs font-medium text-muted-foreground mb-2">採訪問題</div>
            <textarea v-model="surveyQuestion" rows="3" placeholder="例：你認為主角在第三章的決定是否合理？為什麼？"
              class="w-full p-2.5 border border-border rounded-md bg-surface text-foreground text-[13px] resize-y"></textarea>
          </div>

          <Button @click="runSurvey" :disabled="!surveyQuestion.trim() || !selectedChars.size || surveying">
            {{ surveying ? '採訪中...' : `發送採訪（${selectedChars.size} 人）` }}
          </Button>
        </div>

        <!-- Survey results -->
        <div v-if="surveyResults.length" class="px-5 pb-5">
          <div class="text-[13px] font-semibold mb-2.5 flex items-center gap-2">
            採訪結果 <Badge variant="accent">{{ surveyResults.length }}</Badge>
          </div>
          <Card v-for="(r, i) in surveyResults" :key="i" class="mb-2 p-3">
            <div class="flex items-center gap-2 mb-1.5">
              <span class="w-6 h-6 rounded-full bg-surface-alt border border-border flex items-center justify-center text-[11px] font-semibold text-accent shrink-0">{{ (r.character || 'A')[0] }}</span>
              <strong class="text-[13px]">{{ r.character }}</strong>
            </div>
            <div class="text-[13px] leading-relaxed text-secondary-foreground px-3 py-2 rounded-md bg-surface-alt break-words" v-html="renderMd(r.answer)"></div>
          </Card>
        </div>
      </div>
    </Card>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'
import { analyzeNarrative } from '../api/simulation'
import { MessageSquare } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const router = useRouter()
const store = useProjectStore()
const { projectData, projectId, profiles, auditReport } = storeToRefs(store)

// State
const activeTab = ref('chat')
const chatTarget = ref('auditor')
const showCharDropdown = ref(false)
const selectedChar = ref(null)
const selectedCharIdx = ref(null)
const chatInput = ref('')
const chatHistory = ref([])
const chatCache = {}
const sending = ref(false)
const messagesEl = ref(null)

// Survey
const selectedChars = ref(new Set())
const surveyQuestion = ref('')
const surveyResults = ref([])
const surveying = ref(false)

// Use projectStore profiles
const characters = computed(() => profiles.value)

onMounted(() => {
  // If no profiles in store, they will be loaded by Workspace/Sidebar
})

// Tab switching
const selectAuditor = () => {
  saveHistory()
  activeTab.value = 'chat'
  chatTarget.value = 'auditor'
  selectedChar.value = null
  showCharDropdown.value = false
  chatHistory.value = chatCache['auditor'] || []
}

const toggleCharDropdown = () => {
  showCharDropdown.value = !showCharDropdown.value
  if (showCharDropdown.value) {
    activeTab.value = 'chat'
    chatTarget.value = 'character'
  }
}

const selectCharacter = (ch, idx) => {
  saveHistory()
  selectedChar.value = ch
  selectedCharIdx.value = idx
  chatTarget.value = 'character'
  showCharDropdown.value = false
  chatHistory.value = chatCache[`char_${idx}`] || []
}

const toggleChar = (idx) => {
  const s = new Set(selectedChars.value)
  s.has(idx) ? s.delete(idx) : s.add(idx)
  selectedChars.value = s
}

// Chat history cache
const saveHistory = () => {
  if (!chatHistory.value.length) return
  if (chatTarget.value === 'auditor') {
    chatCache['auditor'] = [...chatHistory.value]
  } else if (selectedCharIdx.value !== null) {
    chatCache[`char_${selectedCharIdx.value}`] = [...chatHistory.value]
  }
}

// Send message
const sendMsg = async () => {
  if (!chatInput.value.trim() || sending.value) return
  const msg = chatInput.value.trim()
  chatInput.value = ''

  chatHistory.value.push({ role: 'user', content: msg, timestamp: new Date().toISOString() })
  scrollBottom()
  sending.value = true

  try {
    let response = ''
    if (chatTarget.value === 'auditor') {
      // Simulation delay for "thinking"
      await new Promise(r => setTimeout(r, 1000 + Math.random() * 1000))

      const d = auditReport.value || (await analyzeNarrative({ project_id: projectId.value })).data
      if (d) {
        if (!auditReport.value) store.setAuditReport(d)

        // Simple heuristic: if user asks about "logic", show logic gaps
        if (msg.includes('邏輯') || msg.includes('問題') || msg.includes('漏洞')) {
          const gaps = d.logic_gaps || []
          response = gaps.length
            ? `針對你的問題，我分析了當前圖譜中的邏輯鏈條。發現了 ${gaps.length} 個潛在漏洞，最關鍵的是：**${gaps[0].title || gaps[0]}**。${gaps[0].suggestion || ''}`
            : '我仔細檢查了故事邏輯，目前各個情節點之間的因果關係非常穩固。'
        } else if (msg.includes('角色') || msg.includes('人設')) {
          const issues = d.consistency_issues || []
          response = issues.length
            ? `關於角色設定，我發現了 ${issues.length} 處可能存在的違和感。例如：**${issues[0].title || issues[0]}**。這可能會影響讀者的代入感。`
            : '角色設定與他們在故事中的行為非常一致，沒有發現明顯的人設崩塌。'
        } else {
          response = d.summary || '我是你的敘事分析師。我可以幫你分析故事的邏輯漏洞、情感斷裂或角色設定問題。請問你想了解哪方面的分析？'
        }
      } else {
        response = '抱歉，我現在無法連接到敘事分析引擎。請稍後再試。'
      }
    } else if (chatTarget.value === 'character' && selectedChar.value) {
      await new Promise(r => setTimeout(r, 1500))
      response = `（作為 ${selectedChar.value.name} 回應）：你好。我感覺你在問關於「${msg.slice(0, 10)}...」的事情。角色對話引擎正在深度採樣我的性格參數，很快我就能與你正式交談。`
    } else {
      response = '請先選擇對話目標。'
    }

    chatHistory.value.push({ role: 'assistant', content: response, timestamp: new Date().toISOString() })
  } catch (e) {
    chatHistory.value.push({ role: 'assistant', content: `錯誤：${e.message}`, timestamp: new Date().toISOString() })
  } finally {
    sending.value = false
    scrollBottom()
    saveHistory()
  }
}

// Survey
const runSurvey = async () => {
  if (!surveyQuestion.value.trim() || !selectedChars.value.size || surveying.value) return
  surveying.value = true
  surveyResults.value = []

  // Batch character interview not yet connected to backend
  for (const idx of selectedChars.value) {
    surveyResults.value.push({
      character: characters.value[idx]?.name || `角色${idx}`,
      answer: '批量採訪功能即將上線，敬請期待。'
    })
  }
  surveying.value = false
}

// Helpers
const formatTime = (ts) => {
  if (!ts) return ''
  try { return new Date(ts).toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit' }) }
  catch { return '' }
}

const scrollBottom = () => {
  nextTick(() => { if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight })
}

const renderMd = (text) => {
  if (!text) return ''
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre style="background:var(--surface-alt);padding:8px;border-radius:4px;overflow-x:auto;font-size:12px"><code>$2</code></pre>')
    .replace(/### (.+)/g, '<h4 style="font-size:14px;font-weight:600;margin:8px 0 4px">$1</h4>')
    .replace(/## (.+)/g, '<h3 style="font-size:15px;font-weight:600;margin:10px 0 4px">$1</h3>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code style="background:var(--surface-alt);padding:1px 4px;border-radius:3px;font-size:12px">$1</code>')
    .replace(/^> (.+)$/gm, '<blockquote style="border-left:3px solid var(--accent);padding-left:10px;color:var(--text-secondary);margin:6px 0">$1</blockquote>')
    .replace(/^- (.+)$/gm, '<li style="margin-left:16px">$1</li>')
    .replace(/\n{2,}/g, '</p><p style="margin:4px 0">')
    .replace(/\n/g, '<br>')
}
</script>

<style scoped>
/* Typing dots animation */
.typing-dots span {
  width: 6px; height: 6px;
  border-radius: 50%;
  background: var(--text-muted);
  animation: blink 1.4s infinite both;
}
.typing-dots span:nth-child(2) { animation-delay: 0.2s; }
.typing-dots span:nth-child(3) { animation-delay: 0.4s; }
@keyframes blink { 0%, 80%, 100% { opacity: 0.2; } 40% { opacity: 1; } }
</style>
