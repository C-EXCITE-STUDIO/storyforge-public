<!-- frontend/src/workspace/PageEmotion.vue -->
<template>
  <div class="flex flex-col h-full p-4 gap-3 bg-background text-foreground">
    <div class="flex items-baseline gap-4">
      <h2 class="m-0 text-base font-mono uppercase tracking-[0.05em] text-muted-foreground">情緒軌跡</h2>
      <span class="text-xs text-muted-foreground">點擊圖表添加情緒節點，拖拽調整強度</span>
    </div>
    <div class="flex-1 min-h-0 bg-surface border border-border rounded-md overflow-hidden" ref="chartContainer">
      <EmotionalTimeline
        :trajectory="trajectory"
        :user-nodes="userNodes"
        :total-chapters="totalChapters"
        @node-click="handleNodeClick"
        @node-drag="handleNodeDrag"
      />
    </div>
    <div class="overflow-hidden transition-[height] duration-300 ease-in-out bg-surface border border-border rounded-md px-4"
      :class="selectedNode ? 'h-[280px] overflow-y-auto' : 'h-[44px]'">
      <template v-if="selectedNode">
        <div class="flex items-center gap-3 py-3 border-b border-border font-mono text-[0.85rem]">
          <span>第 {{ selectedNode.chapter_index }} 章</span>
          <span class="px-2 py-0.5 rounded-[10px] text-white text-xs"
            :style="{ background: emotionColor(selectedNode.emotion) }">
            {{ emotionLabel(selectedNode.emotion) }}
          </span>
          <span class="text-[0.7rem] text-muted-foreground px-1.5 py-px border border-border rounded">{{ selectedNode.fugue_stage }}</span>
          <button class="bg-transparent border-none cursor-pointer text-xl text-muted-foreground ml-auto hover:text-foreground" @click="selectedNode = null" title="關閉">&times;</button>
        </div>
        <div class="py-3 flex flex-col gap-2">
          <div class="flex items-center gap-2">
            <label class="text-xs text-muted-foreground min-w-[40px] font-mono">情緒</label>
            <select v-model="editEmotion" @change="updateNode"
              class="bg-background border border-border rounded px-2 py-1 text-foreground text-sm">
              <option v-for="e in emotions" :key="e.value" :value="e.value">{{ e.label }}</option>
            </select>
          </div>
          <div class="flex items-center gap-2">
            <label class="text-xs text-muted-foreground min-w-[40px] font-mono">強度</label>
            <input type="range" min="0" max="1" step="0.05" v-model.number="editIntensity" @input="updateNode" class="flex-1" />
            <span class="font-mono text-xs min-w-[36px] text-right">{{ editIntensity.toFixed(2) }}</span>
          </div>
          <div class="flex items-center gap-2">
            <label class="text-xs text-muted-foreground min-w-[40px] font-mono">備註</label>
            <input type="text" v-model="editNote" @blur="updateNode" placeholder="可選備註..."
              class="bg-background border border-border rounded px-2 py-1 text-foreground text-sm" />
          </div>
          <div class="mt-2 border-t border-border pt-2">
            <h4 class="m-0 mb-2 text-xs text-muted-foreground font-mono">Motifs</h4>
            <div v-for="m in chapterMotifs" :key="m.id" class="flex items-center gap-2 py-0.5 text-sm">
              <span class="text-muted-foreground font-mono text-[0.7rem]">({{ m.motif_type }})</span>
              <span>{{ m.content }}</span>
              <button class="bg-transparent border-none cursor-pointer text-[0.9rem] text-muted-foreground hover:text-foreground" @click="removeMotif(m.id)" title="刪除">&times;</button>
            </div>
            <button class="bg-transparent border border-dashed border-border rounded text-muted-foreground px-2 py-1 cursor-pointer text-xs mt-1 hover:border-muted-foreground hover:text-foreground"
              @click="showMotifForm = !showMotifForm">
              + 添加 motif
            </button>
            <div v-if="showMotifForm" class="flex gap-2 mt-2 flex-wrap">
              <select v-model="newMotif.type"
                class="bg-background border border-border rounded px-2 py-1 text-foreground text-sm">
                <option value="image">image</option>
                <option value="theme">theme</option>
                <option value="phrase">phrase</option>
                <option value="rhythm">rhythm</option>
              </select>
              <input v-model="newMotif.content" placeholder="motif 內容..."
                class="bg-background border border-border rounded px-2 py-1 text-foreground text-sm flex-1 min-w-[120px]" />
              <select v-model="newMotif.tag"
                class="bg-background border border-border rounded px-2 py-1 text-foreground text-sm">
                <option v-for="e in emotions" :key="e.value" :value="e.value">{{ e.label }}</option>
              </select>
              <button class="bg-accent border-none rounded text-white px-3 py-1 cursor-pointer text-xs hover:opacity-90" @click="addMotif">保存</button>
            </div>
          </div>
        </div>
      </template>
      <div v-else class="h-[44px] flex items-center text-muted-foreground text-sm">
        選擇一個節點查看詳情，或點擊圖表添加新的情緒節點
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import EmotionalTimeline from '../components/EmotionalTimeline.vue'
import { getTrajectory, upsertTrajectoryNode, deleteTrajectoryNode, getMotifs, createMotif, deleteMotif } from '../api/style'

const route = useRoute()
const projectId = computed(() => route.params.projectId)

// 數據
const trajectory = ref([])
const userNodes = ref([])
const totalChapters = ref(0)
const selectedNode = ref(null)
const chapterMotifs = ref([])

// 編輯狀態
const editEmotion = ref('')
const editIntensity = ref(0.5)
const editNote = ref('')
const showMotifForm = ref(false)
const newMotif = ref({ type: 'image', content: '', tag: 'neutral' })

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

async function loadData() {
  try {
    const res = await getTrajectory(projectId.value)
    trajectory.value = res.trajectory || []
    userNodes.value = res.user_nodes || []
    totalChapters.value = res.total_chapters || 0
  } catch (e) {
    console.error('載入情緒軌跡失敗:', e)
  }
}

async function loadMotifs(chapterIndex) {
  try {
    const res = await getMotifs(projectId.value, chapterIndex)
    chapterMotifs.value = res.motifs || []
  } catch (e) {
    chapterMotifs.value = []
  }
}

function handleNodeClick(node) {
  selectedNode.value = node
  editEmotion.value = node.emotion
  editIntensity.value = node.intensity
  editNote.value = node.note || ''
  showMotifForm.value = false
  loadMotifs(node.chapter_index)
}

async function handleNodeDrag(node) {
  try {
    await upsertTrajectoryNode(projectId.value, {
      chapter_index: node.chapter_index,
      emotion: node.emotion,
      intensity: node.intensity,
      total_chapters: totalChapters.value,
    })
    // 刷新
    await loadData()
  } catch (e) {
    console.error('更新節點失敗:', e)
  }
}

async function updateNode() {
  if (!selectedNode.value) return
  try {
    await upsertTrajectoryNode(projectId.value, {
      chapter_index: selectedNode.value.chapter_index,
      emotion: editEmotion.value,
      intensity: editIntensity.value,
      note: editNote.value,
      total_chapters: totalChapters.value,
    })
    await loadData()
  } catch (e) {
    console.error('更新節點失敗:', e)
  }
}

async function addMotif() {
  if (!selectedNode.value || !newMotif.value.content) return
  try {
    await createMotif(projectId.value, {
      chapter_index: selectedNode.value.chapter_index,
      motif_type: newMotif.value.type,
      content: newMotif.value.content,
      emotional_tag: newMotif.value.tag,
    })
    newMotif.value = { type: 'image', content: '', tag: 'neutral' }
    showMotifForm.value = false
    await loadMotifs(selectedNode.value.chapter_index)
  } catch (e) {
    console.error('添加 motif 失敗:', e)
  }
}

async function removeMotif(motifId) {
  try {
    await deleteMotif(motifId)
    if (selectedNode.value) await loadMotifs(selectedNode.value.chapter_index)
  } catch (e) {
    console.error('刪除 motif 失敗:', e)
  }
}

onMounted(loadData)
watch(projectId, loadData)
</script>
