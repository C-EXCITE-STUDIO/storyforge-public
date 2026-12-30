<template>
  <section class="rounded-xl border border-border bg-surface p-5 space-y-4">
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h2 class="font-display text-xl">多時間線推演</h2>
        <p class="text-xs text-muted-foreground mt-1">{{ session.structure }} · 主線已完成 {{ done }} / {{ session.total_rounds }} 章</p>
      </div>
      <div class="flex gap-2 flex-wrap">
      <BookEditor v-if="editingBook" :session="session" :project-id="projectId" :lines="lines" @close="editingBook=false" />
      <Button variant="outline" @click="editingBook=true">全書編輯室</Button>
        <Button variant="outline" @click="refresh" :disabled="busy">重新載入</Button>
        <Button variant="outline" @click="download" :disabled="!rounds.length">下載此線</Button>
        <Button variant="outline" @click="$emit('close')" :disabled="busy">返回配置</Button>
      </div>
    </div>
    <div class="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
      <button v-for="l in lines" :key="l.id" @click="select(l.id)" :disabled="busy"
        class="rounded-lg border p-3 text-left min-w-0 cursor-pointer"
        :class="l.id===selected ? 'border-accent bg-accent/10' : 'border-border'">
        <strong class="block truncate">{{ l.title }}</strong>
        <span class="block text-xs mt-1">{{ l.era }} · {{ l.current_round }} / {{ l.limit }} · {{ state(l) }}</span>
        <progress class="w-full h-1" :max="l.limit" :value="l.current_round" />
      </button>
    </div>
    <p v-if="error" role="alert" class="text-red-500 text-sm">{{ error }}</p>
    <template v-if="line">
      <details v-if="line.ledger" open class="rounded-lg border border-border p-3 text-sm space-y-2">
        <summary class="cursor-pointer font-medium">語義審稿 · 本線最新狀態</summary>
        <p class="text-xs text-muted-foreground">模型依引文推斷，請核對原文。自動發現的線索不會鎖定章序。每次推進含重試最多六次模型請求。</p>
        <p v-for="p in line.ledger.people" :key="p.name"><strong>{{ p.name }}</strong> · 第 {{ p.chapter }} 章　{{ p.state }}<br />「{{ p.quote }}」</p>
        <p v-for="h in line.ledger.open" :key="h.label">未解 · 第 {{ h.chapter }} 章 · {{ h.label }}　「{{ h.quote }}」</p>
      </details>
      <div v-if="line.continuity?.checklist.length || line.continuity?.facts.length" class="p-3 rounded-lg border border-border text-sm space-y-2">
        <p v-for="fact in line.continuity.facts" :key="fact">固定設定 · {{ fact }}</p>
        <p v-for="h in line.continuity.checklist" :key="h.id">{{ h.id }} · 第 {{ h.plant }} → {{ h.due }} 章 · {{ h.state }}　{{ h.proof?.quote }}</p>
        <p v-if="line.continuity.blocked.length" role="status">等待前因 · {{ line.continuity.blocked.join('、') }}</p>
        <p v-for="cause in rounds[chapter-1]?.causes" :key="cause.id">前因 · {{ cause.id }} 第 {{ cause.chapter }} 章 · {{ cause.quote }}</p>
      </div>
      <div class="flex gap-2 flex-wrap">
        <input class="flex-1 min-w-0 border border-border rounded-md bg-transparent px-3" v-model="direction" placeholder="本章指示（可留空）" />
        <Button @click="next(true)" :disabled="busy || line.continuity?.blocked.length || line.status==='COMPLETED' || line.step_state==='running'">
          {{ busy ? '處理中…' : line.step_state==='ready' ? '復原已生成章節' : '推進此線' }}
        </Button>
        <Button variant="outline" @click="next(false)" :disabled="busy || done>=session.total_rounds">依結構推進</Button>
      </div>
      <p class="text-xs text-muted-foreground">各線獨立保存記憶。平行模式按順序輪替，編辮模式每輪反向，套娃模式依序進入後反向收束。前因未完成時自動跳過該線。分支不計入主線。未滿足原句時會額外重寫一次，可能產生費用。</p>
      <div v-if="rounds.length" class="space-y-3">
        <select class="p-2 border border-border rounded-md bg-surface" v-model.number="chapter">
          <option v-for="r in rounds" :key="r.round_num" :value="r.round_num">第 {{ r.round_num }} 章</option>
        </select>
        <div v-if="review" class="text-sm space-y-2">
          <p v-for="p in review.states" :key="p.name">本章 · {{ p.name }} · {{ p.state }}　「{{ p.quote }}」</p>
          <p v-for="h in review.seeds" :key="h.label">發現 · {{ h.label }}　「{{ h.quote }}」</p>
          <p v-for="h in review.resolved" :key="h.label">回應第 {{ h.planted }} 章 · {{ h.label }}　「{{ h.quote }}」</p>
          <p v-for="r in review.revisions" :key="r">初稿已重寫 · {{ r }}</p>
        </div>
        <article class="whitespace-pre-wrap font-serif leading-loose max-h-[50vh] overflow-auto px-3">{{ rounds[chapter-1]?.narrative }}</article>
        <details class="p-3 border border-border rounded-lg">
          <summary class="cursor-pointer">從第 {{ chapter }} 章建立「假如」分支</summary>
          <div class="flex flex-wrap gap-2 mt-3">
            <input class="flex-1 border border-border rounded-md bg-transparent px-3" v-model="premise" placeholder="從此刻起，哪個決定改變了？" />
            <Button @click="fork" :disabled="busy || !premise.trim()">建立分支（續寫三章）</Button>
          </div>
        </details>
      </div>
      <p v-else class="text-muted-foreground text-sm">選擇時間線，推進第一章。生成完成後會自動保存。</p>
    </template>
  </section>
</template>
<script setup>
import BookEditor from './BookEditor.vue'
const editingBook = ref(false)
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Button } from '@/components/ui/button'
import { getStorylines, stepSpecificStoryline, stepMultiTimeline, createWhatIf } from '../../api/simulation'

const props = defineProps({ session: { type: Object, required: true }, projectId: String })
defineEmits(['close'])
const lines = ref([]), rounds = ref([]), selected = ref(''), chapter = ref(0)
const direction = ref(''), premise = ref(''), busy = ref(false), error = ref('')
const review = computed(() => rounds.value[chapter.value - 1]?.review)
const line = computed(() => lines.value.find(l => l.id === selected.value))
const done = computed(() => lines.value.reduce((sum,l) => sum + (l.parent ? 0 : l.current_round),0))
const base = () => ({ session_id: props.session.id, project_id: props.projectId })
const state = l => l.status==='COMPLETED' ? '已完成' : ({ready:'待復原', running:'生成中', interrupted:'可重試'})[l.step_state] || (l.parent ? '分支' : '可推進')

async function run(fn) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await fn() }
  catch (e) { error.value = (e.response?.data?.error || e.message) + '。請重新載入進度。' }
  finally { busy.value = false }
}
async function read(id) {
  const res = await getStorylines(props.session.id, { project_id: props.projectId, storyline_id: id })
  selected.value = id
  rounds.value = res.data
  chapter.value = rounds.value.length
}
async function load(id) {
  const res = await getStorylines(props.session.id, { project_id: props.projectId })
  lines.value = res.data
  if (lines.value.length) await read(id || lines.value[0].id)
}
const refresh = () => run(() => load(selected.value))
const select = id => run(() => read(id))
const next = manual => run(async () => {
  const data = { ...base(), director_interventions: { narrative_direction: direction.value } }
  const res = manual
    ? await stepSpecificStoryline({ ...data, storyline_id: selected.value, expected_round: line.value.current_round })
    : await stepMultiTimeline({ ...data, expected_total: done.value })
  direction.value = ''
  await load(res.data.storyline_id)
})
const fork = () => run(async () => {
  const res = await createWhatIf({ ...base(), storyline_id: selected.value, parent_round: chapter.value, branch_premise: premise.value })
  premise.value = ''
  await load(res.data.storyline_id)
})
function download() {
  const text = '# ' + line.value.title + '\n\n' + rounds.value.map(r => '## 第 ' + r.round_num + ' 章\n\n' + r.narrative).join('\n\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([text], {type:'text/markdown;charset=utf-8'}))
  link.download = line.value.title.replace(/[\\/:*?"<>|]/g, '_') + '.md'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
onMounted(() => {
  window.addEventListener('storyforge-recovered', refresh)
  refresh()
})
onUnmounted(() => window.removeEventListener('storyforge-recovered', refresh))
</script>
