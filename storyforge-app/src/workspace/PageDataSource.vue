<template>
  <div class="max-w-[900px] pb-6">
    <!-- Section 1: Vault Source (primary) -->
    <section class="mb-4 border border-border rounded-xl overflow-hidden">
      <div class="flex items-center gap-2.5 px-5 py-3.5 bg-surface cursor-pointer select-none transition-colors duration-150 hover:bg-surface-alt" @click="toggleSection('vault')">
        <span class="text-lg">&#x1F4C2;</span>
        <h2 class="font-display text-[17px] m-0">Obsidian Vault</h2>
        <span v-if="vaultLinked" class="text-[10px] font-mono px-2 py-0.5 rounded-full ml-auto mr-2"
          :class="vaultSynced ? 'bg-[rgba(34,197,94,0.1)] text-success' : 'bg-[rgba(201,169,89,0.1)] text-accent'">
          {{ vaultSynced ? '已同步' : '已連接' }}
        </span>
        <span class="text-xs text-muted-foreground">{{ expanded.vault ? '▾' : '▸' }}</span>
      </div>

      <div v-show="expanded.vault" class="p-5">
        <!-- Not linked yet -->
        <div v-if="!vaultLinked">
          <p class="text-[13px] text-secondary-foreground mb-3 leading-relaxed">連接 Obsidian Vault 目錄，自動同步 Markdown 文件並提取世界觀結構。</p>
          <div class="flex gap-2">
            <input v-model="vaultPath" type="text"
              placeholder="Vault 路徑 (例: E:\三體 或 /mnt/e/三體)"
              class="flex-1 bg-surface border border-border rounded-md px-3 py-2 text-[13px] text-foreground focus:outline-none focus:border-accent"
              @keyup.enter="handleLink"
            />
            <Button @click="handleLink" :disabled="loading">
              {{ loading ? '連接中...' : '連接' }}
            </Button>
          </div>
        </div>

        <!-- Linked: status + actions -->
        <div v-else>
          <div class="grid grid-cols-[1fr_auto_auto] gap-4 mb-4 max-md:grid-cols-1">
            <div>
              <span class="block text-[10px] text-muted-foreground mb-0.5">Vault 路徑</span>
              <span class="text-xs font-mono">{{ vaultPath }}</span>
            </div>
            <div>
              <span class="block text-[10px] text-muted-foreground mb-0.5">文件數</span>
              <span class="text-xs font-mono">{{ vaultFileCount }}</span>
            </div>
            <div>
              <span class="block text-[10px] text-muted-foreground mb-0.5">同步狀態</span>
              <span class="text-xs font-mono" :class="vaultSynced ? 'text-success' : 'text-accent'">
                {{ vaultSynced ? 'synced' : 'pending' }}
              </span>
            </div>
          </div>

          <div class="flex gap-2">
            <Button variant="outline" @click="handleScan" :disabled="loading">
              {{ scanProgress ? `掃描中 ${scanProgress}%` : '掃描 Vault' }}
            </Button>
            <Button class="bg-[rgba(201,169,89,0.12)] text-accent border border-accent/30 hover:bg-[rgba(201,169,89,0.2)]" @click="handleGenerateOntology" :disabled="loading">
              提取本體
            </Button>
          </div>

          <!-- Scan progress bar -->
          <div v-if="scanProgress && scanProgress < 100" class="flex items-center gap-2 mt-3">
            <div class="flex-1 h-1 bg-surface-alt rounded-sm overflow-hidden">
              <div class="h-full bg-accent rounded-sm transition-[width] duration-500 ease-out" :style="{ width: scanProgress + '%' }"></div>
            </div>
            <span class="font-mono text-[11px] text-muted-foreground">{{ scanProgress }}%</span>
          </div>
        </div>

        <div v-if="vaultError" class="text-xs text-error mt-2">{{ vaultError }}</div>
      </div>
    </section>

    <!-- Section 2: Manual Upload (secondary, collapsible) -->
    <section class="mb-4 border border-border rounded-xl overflow-hidden">
      <div class="flex items-center gap-2.5 px-5 py-3.5 bg-surface cursor-pointer select-none transition-colors duration-150 hover:bg-surface-alt" @click="toggleSection('upload')">
        <span class="text-lg">&#x1F4C4;</span>
        <h2 class="font-display text-[17px] m-0">手動上傳</h2>
        <span class="text-xs text-muted-foreground">{{ expanded.upload ? '▾' : '▸' }}</span>
      </div>

      <div v-show="expanded.upload" class="p-5">
        <div class="grid grid-cols-2 gap-5 max-md:grid-cols-1">
          <div>
            <div class="border-2 border-dashed border-border rounded-md py-8 px-4 text-center cursor-pointer transition-colors duration-200 hover:border-accent hover:bg-[rgba(201,169,89,0.04)]"
              :class="{ '!border-accent !bg-[rgba(201,169,89,0.04)]': isDragOver }"
              @dragover.prevent="isDragOver = true"
              @dragleave.prevent="isDragOver = false"
              @drop.prevent="handleDrop"
              @click="triggerInput"
            >
              <input ref="fileInput" type="file" multiple accept=".pdf,.md,.txt"
                @change="handleFileSelect" style="display:none" :disabled="uploading" />
              <FileText :size="28" style="margin-bottom:6px" class="text-muted-foreground" />
              <p class="text-secondary-foreground text-sm">拖拽文件到此處</p>
              <p class="font-mono text-[11px] text-muted-foreground mt-1">PDF / Markdown / TXT</p>
            </div>
            <div v-if="files.length" class="mt-3">
              <div v-for="(f, i) in files" :key="i" class="flex items-center py-1.5 border-b border-border">
                <Badge variant="secondary" class="text-[9px]">{{ f.name.split('.').pop().toUpperCase() }}</Badge>
                <span class="flex-1 ml-2 text-xs">{{ f.name }}</span>
                <Button variant="ghost" size="sm" @click="files.splice(i,1)">&times;</Button>
              </div>
            </div>
          </div>
          <div>
            <label class="text-xs font-medium block mb-1 text-secondary-foreground">
              模擬需求描述
            </label>
            <textarea v-model="requirement" rows="5"
              class="w-full px-3 py-2 border border-border rounded-md bg-surface text-foreground resize-y text-[13px] leading-relaxed focus:outline-none focus:border-accent"
              placeholder="描述你想模擬的故事場景或世界觀需求..."
            ></textarea>
            <div class="mt-3 text-right">
              <Button @click="handleUpload" :disabled="!canUpload || uploading">
                {{ uploading ? '生成中...' : '上傳並生成本體' }}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Section 4: Import Legacy Data -->
    <section v-if="!vaultLinked" class="mb-4 border border-border rounded-xl overflow-hidden">
      <div class="flex items-center gap-2.5 px-5 py-3.5 bg-surface cursor-pointer select-none transition-colors duration-150 hover:bg-surface-alt" @click="toggleSection('import')">
        <span class="text-lg">&#x1F4E5;</span>
        <h2 class="font-display text-[17px] m-0">匯入舊數據</h2>
        <span class="text-xs text-muted-foreground">{{ expanded.import ? '▾' : '▸' }}</span>
      </div>

      <div v-show="expanded.import" class="p-5">
        <p class="text-[13px] text-secondary-foreground mb-3 leading-relaxed">從 StoryForge JSON 項目匯入已有數據，或從純文字按章節分割。</p>

        <div class="flex gap-1">
          <Button variant="ghost" size="sm" :class="{ 'bg-[rgba(201,169,89,0.12)] text-accent border border-accent/30': importTab === 'json' }" @click="importTab = 'json'">JSON 項目</Button>
          <Button variant="ghost" size="sm" :class="{ 'bg-[rgba(201,169,89,0.12)] text-accent border border-accent/30': importTab === 'text' }" @click="importTab = 'text'">純文字</Button>
        </div>

        <!-- JSON import -->
        <div v-if="importTab === 'json'" class="mt-3">
          <div class="border-2 border-dashed border-border rounded-md py-5 px-4 text-center cursor-pointer transition-colors duration-200 hover:border-accent hover:bg-[rgba(201,169,89,0.04)]" style="padding:20px" @click="$refs.jsonInput.click()">
            <input ref="jsonInput" type="file" accept=".json" @change="handleJsonSelect" style="display:none" />
            <p class="text-[13px] text-secondary-foreground">選擇 StoryForge .json 項目文件</p>
          </div>
          <div v-if="importPreview" class="mt-3 p-2.5 bg-surface-alt rounded-md text-xs">
            <p><strong>{{ importPreview.name }}</strong> — {{ importPreview.entities || 0 }} 實體 · {{ importPreview.chapters || 0 }} 章節</p>
          </div>
          <Button class="mt-3" @click="handleImportJson" :disabled="!importPreview || importing">
            {{ importing ? '匯入中...' : '匯入' }}
          </Button>
        </div>

        <!-- Text import -->
        <div v-if="importTab === 'text'" class="mt-3">
          <label class="text-xs font-medium block mb-1 text-secondary-foreground">
            章節分割符（正則表達式）
          </label>
          <input v-model="chapterPattern"
            class="w-full bg-surface border border-border rounded-md px-3 py-2 text-[13px] text-foreground focus:outline-none focus:border-accent mb-2"
            placeholder="第[一二三四五六七八九十百千\d]+章" />
          <div class="border-2 border-dashed border-border rounded-md py-5 px-4 text-center cursor-pointer transition-colors duration-200 hover:border-accent hover:bg-[rgba(201,169,89,0.04)]" @click="$refs.textInput.click()">
            <input ref="textInput" type="file" accept=".txt,.md" @change="handleTextSelect" style="display:none" />
            <p class="text-[13px] text-secondary-foreground">選擇 .txt 或 .md 文件</p>
          </div>
          <div v-if="textPreview" class="mt-2 text-xs text-muted-foreground">
            預覽：將分割為 {{ textPreview }} 個章節
          </div>
          <Button class="mt-3" @click="handleImportText" :disabled="!textPreview || importing">
            {{ importing ? '匯入中...' : '按章節匯入' }}
          </Button>
        </div>

        <div v-if="importResult" class="mt-3 p-2.5 bg-surface-alt rounded-md text-xs font-mono">
          {{ importResult }}
        </div>
      </div>
    </section>

    <!-- Section 3: Ontology Overview (shown when data exists) -->
    <section v-if="hasOntology" class="mb-4 border border-border rounded-xl overflow-hidden">
      <div class="flex items-center gap-2.5 px-5 py-3.5 bg-surface cursor-pointer select-none transition-colors duration-150 hover:bg-surface-alt" @click="toggleSection('ontology')">
        <span class="text-lg">&#x1F4CA;</span>
        <h2 class="font-display text-[17px] m-0">本體概覽</h2>
        <span class="font-mono text-[11px] text-muted-foreground ml-auto mr-2">
          {{ entityTypes.length }} 實體 · {{ edgeTypes.length }} 關係
        </span>
        <span class="text-xs text-muted-foreground">{{ expanded.ontology ? '▾' : '▸' }}</span>
      </div>

      <div v-show="expanded.ontology" class="p-5">
        <!-- Analysis summary -->
        <div v-if="ontology.analysis_summary" class="bg-[rgba(201,169,89,0.06)] border border-[rgba(201,169,89,0.15)] rounded-md px-4 py-3 mb-4 text-[13px] text-secondary-foreground leading-relaxed">
          <p>{{ ontology.analysis_summary }}</p>
        </div>

        <div class="grid grid-cols-2 gap-5 max-md:grid-cols-1">
          <!-- Entity Types -->
          <div>
            <h3 class="text-sm font-semibold mb-2.5">實體類型</h3>
            <Card v-for="e in entityTypes" :key="e.name" class="mb-1.5 cursor-pointer hover:bg-surface-alt transition-colors duration-150" @click="toggleEntity(e.name)">
              <CardContent class="p-2.5">
                <div class="flex items-center gap-1.5 mb-0.5">
                  <span class="w-2 h-2 rounded-full bg-accent"></span>
                  <strong class="text-[13px]">{{ e.name }}</strong>
                  <span class="font-mono text-[10px] text-muted-foreground">{{ (e.attributes || []).length }} attrs</span>
                </div>
                <p class="text-xs text-secondary-foreground">{{ e.description }}</p>
                <div v-if="expandedEntities[e.name]" class="mt-1.5 pt-1.5 border-t border-border">
                  <div v-if="e.attributes && e.attributes.length" class="mb-1.5">
                    <div v-for="attr in e.attributes" :key="attr.name" class="text-[10px] text-secondary-foreground my-px pl-2.5">
                      <span class="font-mono text-accent">{{ attr.name }}</span>
                      <span class="text-muted-foreground"> ({{ attr.type }})</span>
                      <span v-if="attr.description"> — {{ attr.description }}</span>
                    </div>
                  </div>
                  <div v-if="e.examples && e.examples.length" class="flex gap-1 flex-wrap">
                    <Badge v-for="ex in e.examples" :key="ex" variant="secondary" class="text-[9px]">{{ ex }}</Badge>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
          <!-- Edge Types -->
          <div>
            <h3 class="text-sm font-semibold mb-2.5">關係類型</h3>
            <Card v-for="r in edgeTypes" :key="r.name" class="mb-1.5">
              <CardContent class="p-2.5">
                <strong class="font-mono text-xs text-accent">{{ r.name }}</strong>
                <p class="text-xs text-secondary-foreground my-0.5">{{ r.description }}</p>
                <div v-if="r.source_targets && r.source_targets.length">
                  <span v-for="st in r.source_targets" :key="st.source + st.target"
                    class="font-mono text-[10px] block my-px">
                    {{ st.source }} &rarr; {{ st.target }}
                  </span>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>

        <div class="mt-4 text-right">
          <Button @click="$router.push({ name: 'graph' })">進入圖譜 &rarr;</Button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { FileText } from 'lucide-vue-next'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'
import { linkVault, scanVault, getVaultStatus, generateVaultOntology } from '../api/vault'
import { uploadChapter } from '../api/chapter'
import { generateOntology } from '../api/ontology'
import { getTaskStatus } from '../api/task'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const router = useRouter()
const store = useProjectStore()
const { projectData } = storeToRefs(store)

// === Section expand state ===
const expanded = reactive({ vault: true, upload: false, ontology: true, import: false })
const expandedEntities = reactive({})
const toggleSection = (key) => { expanded[key] = !expanded[key] }
const toggleEntity = (name) => { expandedEntities[name] = !expandedEntities[name] }

// === Vault state ===
const vaultPath = ref('')
const vaultLinked = ref(false)
const vaultSynced = ref(false)
const vaultFileCount = ref(0)
const vaultError = ref('')
const loading = ref(false)
const scanProgress = ref(0)
let scanPollTimer = null

// === Upload state ===
const files = ref([])
const requirement = ref('')
const uploading = ref(false)
const isDragOver = ref(false)
const fileInput = ref(null)

// === Ontology computed ===
const ontology = computed(() => projectData.value?.ontology || null)
const hasOntology = computed(() => {
  const o = ontology.value
  return o && ((o.entity_types && o.entity_types.length) || (o.edge_types && o.edge_types.length) || o.analysis_summary)
})
const entityTypes = computed(() => ontology.value?.entity_types || [])
const edgeTypes = computed(() => ontology.value?.edge_types || [])
const canUpload = computed(() => files.value.length > 0 && requirement.value.trim())

// === Import state ===
const importTab = ref('json')
const importPreview = ref(null)
const textPreview = ref(null)
const chapterPattern = ref('第[一二三四五六七八九十百千\\d]+章')
const importing = ref(false)
const importResult = ref('')

// === Project ID helper ===
const effectiveProjectId = () => store.projectId || projectData.value?.project_id

// === Vault actions ===
const fetchStatus = async () => {
  const pid = effectiveProjectId()
  if (!pid || pid === 'new') return
  try {
    const res = await getVaultStatus(pid)
    if (res.success && res.data?.vault_path) {
      vaultPath.value = res.data.vault_path
      vaultLinked.value = true
      vaultSynced.value = res.data.synced > 0
      vaultFileCount.value = res.data.total_files || 0
    }
  } catch (err) {
    console.warn('Vault status fetch failed:', err)
  }
}

const handleLink = async () => {
  if (!vaultPath.value) return
  loading.value = true
  vaultError.value = ''
  try {
    const pid = effectiveProjectId()
    const res = await linkVault({ project_id: pid, vault_path: vaultPath.value })
    if (res.success) {
      vaultLinked.value = true
      await fetchStatus()
    } else {
      vaultError.value = res.error || '連接失敗'
    }
  } catch (err) {
    vaultError.value = '連接請求失敗'
  } finally {
    loading.value = false
  }
}

const handleScan = async () => {
  loading.value = true
  vaultError.value = ''
  scanProgress.value = 5
  try {
    const pid = effectiveProjectId()
    const res = await scanVault({ project_id: pid })
    if (res.success && res.data?.task_id) {
      startScanPolling(res.data.task_id)
    } else {
      scanProgress.value = 0
      loading.value = false
    }
  } catch (err) {
    vaultError.value = '掃描請求失敗'
    scanProgress.value = 0
    loading.value = false
  }
}

const startScanPolling = (taskId) => {
  if (scanPollTimer) clearInterval(scanPollTimer)
  scanPollTimer = setInterval(async () => {
    try {
      const status = await getTaskStatus(taskId)
      if (status.success && status.data) {
        const pct = status.data.progress || status.data.percent
        if (pct != null) scanProgress.value = Math.min(95, pct)

        if (status.data.status === 'completed' || status.data.completed) {
          clearInterval(scanPollTimer)
          scanPollTimer = null
          scanProgress.value = 100
          loading.value = false
          // Refresh project data to pick up graph_id, profiles, etc.
          await store.loadProject(effectiveProjectId())
          await fetchStatus()
        } else if (status.data.status === 'failed') {
          clearInterval(scanPollTimer)
          scanPollTimer = null
          vaultError.value = '掃描失敗'
          scanProgress.value = 0
          loading.value = false
        }
      }
    } catch {
      clearInterval(scanPollTimer)
      scanPollTimer = null
      loading.value = false
    }
  }, 2000)
}

const handleGenerateOntology = async () => {
  loading.value = true
  vaultError.value = ''
  try {
    const pid = effectiveProjectId()
    const res = await generateVaultOntology({ project_id: pid })
    if (res.success) {
      // Poll for ontology task completion
      if (res.data?.task_id) {
        const pollTimer = setInterval(async () => {
          try {
            const status = await getTaskStatus(res.data.task_id)
            if (status.data?.status === 'completed' || status.data?.completed) {
              clearInterval(pollTimer)
              await store.loadProject(pid)
              expanded.ontology = true
              loading.value = false
            } else if (status.data?.status === 'failed') {
              clearInterval(pollTimer)
              vaultError.value = '本體提取失敗'
              loading.value = false
            }
          } catch { clearInterval(pollTimer); loading.value = false }
        }, 2000)
      } else {
        loading.value = false
      }
    }
  } catch (err) {
    vaultError.value = '本體提取失敗'
    loading.value = false
  }
}

// === Upload actions ===
const triggerInput = () => { if (!uploading.value) fileInput.value?.click() }
const handleFileSelect = (e) => { files.value.push(...Array.from(e.target.files)) }
const handleDrop = (e) => {
  isDragOver.value = false
  if (!uploading.value) files.value.push(...Array.from(e.dataTransfer.files))
}

const handleUpload = async () => {
  if (!canUpload.value || uploading.value) return
  uploading.value = true
  try {
    const fd = new FormData()
    files.value.forEach(f => fd.append('files', f))
    fd.append('project_name', projectData.value?.name || 'Untitled')
    fd.append('simulation_requirement', requirement.value)
    const res = await generateOntology(fd)
    if (res.success) {
      store.setProjectId(res.data.project_id)
      await router.replace({ name: 'data-source', params: { projectId: res.data.project_id } })
      store.updateProjectData({ ...res.data, requirement: requirement.value })
      expanded.ontology = true
    }
  } catch (e) {
    console.error('Upload failed:', e)
  } finally {
    uploading.value = false
  }
}

// === Import actions ===
const handleJsonSelect = async (e) => {
  const file = e.target.files[0]
  if (!file) return
  try {
    const text = await file.text()
    const data = JSON.parse(text)
    importPreview.value = {
      name: data.name || data.project_name || file.name,
      entities: (data.entities || data.nodes || []).length,
      chapters: (data.chapters || []).length,
      raw: data,
    }
  } catch (err) {
    importPreview.value = null
    importResult.value = `JSON 解析失敗: ${err.message}`
  }
}

const handleImportJson = async () => {
  if (!importPreview.value) return
  importing.value = true
  importResult.value = '匯入中...'
  try {
    const pid = effectiveProjectId()
    const data = importPreview.value.raw

    // Upload chapters if present
    if (data.chapters?.length) {
      for (const ch of data.chapters) {
        await uploadChapter(pid, {
          chapter_text: ch.raw_text || ch.text || ch.content || '',
            chapter_num: ch.chapter_num || ch.number,
        })
      }
    }

    importResult.value = `匯入完成: ${data.chapters?.length || 0} 章節已上傳`
    importPreview.value = null
    await store.loadProject(pid)
  } catch (err) {
    importResult.value = `匯入失敗: ${err.message}`
  } finally {
    importing.value = false
  }
}

const handleTextSelect = async (e) => {
  const file = e.target.files[0]
  if (!file) return
  try {
    const text = await file.text()
    const pat = new RegExp(chapterPattern.value, 'g')
    const matches = [...text.matchAll(pat)]
    textPreview.value = matches.length || 1
    // Store for import
    importPreview.value = { text, fileName: file.name }
  } catch (err) {
    textPreview.value = null
    importResult.value = `文件讀取失敗: ${err.message}`
  }
}

const handleImportText = async () => {
  if (!importPreview.value?.text) return
  importing.value = true
  importResult.value = '分割中...'
  try {
    const pid = effectiveProjectId()
    const text = importPreview.value.text
    const pat = new RegExp(chapterPattern.value)
    const parts = text.split(pat).filter(s => s.trim())
    // Find chapter numbers from matches
    const numPat = /(\d+)/
    const matches = [...text.matchAll(new RegExp(chapterPattern.value, 'g'))]

    let chapterNum = 1
    for (let i = 0; i < parts.length; i++) {
      const numMatch = matches[i - 1]?.[0]?.match(numPat)
      chapterNum = numMatch ? parseInt(numMatch[1]) : i + 1

      await uploadChapter(pid, {
          chapter_text: parts[i].trim(),
          chapter_num: chapterNum,
        })
    }

    importResult.value = `匯入完成: ${parts.length} 章節已上傳`
    await store.loadProject(pid)
  } catch (err) {
    importResult.value = `匯入失敗: ${err.message}`
  } finally {
    importing.value = false
  }
}

// === Init ===
onMounted(() => {
  const data = projectData.value || {}
  requirement.value = data.requirement || data.simulation_requirement || ''
  fetchStatus()
})
</script>
