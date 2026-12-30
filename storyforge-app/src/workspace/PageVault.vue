<template>
  <div v-if="isTauri" class="flex h-full bg-surface">
    <!-- File tree panel (collapsible) -->
    <div
      class="w-[260px] min-w-[200px] border-r border-border overflow-hidden transition-[width,min-width] duration-200"
      :class="{ 'w-0 min-w-0 !border-r-0': treeCollapsed }"
    >
      <VaultTree
        :tree="tree"
        :selected-path="currentFilePath"
        @select="openFile"
        @refresh="refreshTree"
        @create="handleCreate"
      />
    </div>
    <button
      class="relative z-[1] bg-surface border border-border border-l-0 rounded-r px-1 py-2 cursor-pointer text-secondary-foreground flex items-center self-center hover:text-accent"
      @click="treeCollapsed = !treeCollapsed"
      :title="treeCollapsed ? '展開文件樹' : '收起文件樹'"
    >
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <polyline v-if="treeCollapsed" points="9 18 15 12 9 6"/>
        <polyline v-else points="15 18 9 12 15 6"/>
      </svg>
    </button>

    <!-- Editor area -->
    <div class="flex-1 flex flex-col overflow-hidden">
      <!-- Toolbar -->
      <div v-if="currentFilePath" class="flex items-center gap-2 px-4 py-1.5 border-b border-border text-xs">
        <span class="flex-1 text-secondary-foreground font-mono overflow-hidden text-ellipsis whitespace-nowrap">{{ currentFilePath }}</span>
        <span
          class="text-[11px] px-2 rounded-lg"
          :class="{
            'text-green-500 bg-green-500/8': saveStatus === 'saved',
            'text-accent bg-accent/8': saveStatus === 'saving',
            'text-red-500 bg-red-500/8': saveStatus === 'dirty',
          }"
        >{{ saveStatusLabel }}</span>
        <button
          class="text-[11px] px-3 py-1 border border-border rounded bg-transparent text-foreground cursor-pointer hover:border-accent hover:text-accent disabled:opacity-50 disabled:cursor-not-allowed"
          @click="syncToGraph"
          :disabled="syncing"
        >
          {{ syncing ? '同步中...' : '同步到圖譜' }}
        </button>
        <div class="relative">
          <button
            class="text-[11px] px-3 py-1 border border-border rounded bg-transparent text-foreground cursor-pointer hover:border-accent hover:text-accent"
            @click="showSyncMenu = !showSyncMenu"
            title="圖譜同步"
          >
            圖譜同步 ▾
          </button>
          <div v-if="showSyncMenu" class="absolute top-full right-0 mt-1 min-w-[160px] p-1 z-20 bg-surface border border-border rounded shadow-lg">
            <button
              v-for="item in [
                { action: () => doSync('to_vault'), label: '圖譜 → Vault' },
                { action: () => doSync('to_graph'), label: 'Vault → 圖譜' },
                { action: () => doSync('bidirectional'), label: '雙向同步' },
              ]"
              :key="item.label"
              :disabled="syncing"
              class="block w-full text-left px-3 py-1.5 border-none bg-transparent text-foreground cursor-pointer text-xs rounded hover:bg-surface-alt disabled:opacity-50 disabled:cursor-not-allowed"
              @click="item.action"
            >{{ item.label }}</button>
            <hr class="border-none border-t border-border my-1">
            <button
              class="block w-full text-left px-3 py-1.5 border-none bg-transparent text-foreground cursor-pointer text-xs rounded hover:bg-surface-alt"
              @click="checkSyncStatus"
            >查看狀態</button>
          </div>
        </div>
        <span v-if="syncStatusText" class="text-[10px] font-mono text-muted-foreground bg-surface-alt px-2 rounded-lg">{{ syncStatusText }}</span>
        <button
          class="text-[11px] px-3 py-1 border border-border rounded bg-transparent text-foreground cursor-pointer hover:border-accent hover:text-accent"
          :class="{ 'bg-accent/12 text-accent border-accent': outlineVisible }"
          @click="outlineVisible = !outlineVisible"
          title="切換大綱"
        >
          大綱
        </button>
        <button
          class="text-[11px] px-3 py-1 border border-border rounded bg-transparent text-foreground cursor-pointer hover:border-accent hover:text-accent"
          :class="{ 'bg-accent/12 text-accent border-accent': contextVisible }"
          @click="contextVisible = !contextVisible"
          title="切換上下文"
        >
          上下文
        </button>
        <button
          class="text-[11px] px-3 py-1 border border-border rounded bg-transparent text-foreground cursor-pointer hover:border-accent hover:text-accent"
          :class="{ 'bg-accent/12 text-accent border-accent': historyVisible }"
          @click="historyVisible = !historyVisible"
          title="版本歷史"
        >
          歷史
        </button>
        <button
          class="text-[11px] px-3 py-1 border border-border rounded bg-transparent text-foreground cursor-pointer hover:border-accent hover:text-accent"
          :class="{ 'bg-accent/12 text-accent border-accent': backlinkVisible }"
          @click="backlinkVisible = !backlinkVisible"
          title="反向連結"
        >
          連結
        </button>
      </div>

      <!-- Editor or empty state -->
      <div v-if="currentContent !== null" class="flex-1 flex overflow-hidden">
        <VaultEditor
          ref="editorRef"
          :content="currentContent"
          :file-path="currentFilePath"
          @save="saveFile"
          @change="onContentChange"
        />
        <OutlinePanel
          v-if="outlineVisible"
          :content="currentContent"
          :metadata="currentMetadata"
          :editor-view="editorView"
        />
        <ContextPanel
          v-if="contextVisible && currentFilePath"
          :file-path="currentFilePath"
          :project-id="projectId"
        />
        <HistoryPanel
          v-if="historyVisible"
          :current-file-path="currentFilePath"
          @close="historyVisible = false"
          @rollback="onRollback"
        />
        <BacklinkPanel
          v-if="backlinkVisible && currentFilePath"
          :file-path="currentFilePath"
          @close="backlinkVisible = false"
          @navigate="navigateToBacklink"
        />
      </div>
      <div v-else class="flex-1 flex flex-col items-center justify-center text-secondary-foreground gap-2">
        <div class="opacity-30">
          <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
        </div>
        <p class="text-sm m-0">選擇文件開始編輯</p>
        <p v-if="!vaultPath" class="text-xs opacity-60">請先在「資料來源」頁面連結 Vault</p>
      </div>
    </div>
  </div>

  <!-- Non-Tauri fallback -->
  <div v-else class="flex items-center justify-center h-full text-secondary-foreground">
    <p>Vault 編輯功能僅在桌面應用中可用</p>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, computed } from 'vue'
import { useRoute } from 'vue-router'
import VaultTree from '@/components/vault/VaultTree.vue'
import VaultEditor from '@/components/vault/VaultEditor.vue'
import OutlinePanel from '@/components/vault/OutlinePanel.vue'
import ContextPanel from '@/components/vault/ContextPanel.vue'
import HistoryPanel from '@/components/git/HistoryPanel.vue'
import BacklinkPanel from '@/components/vault/BacklinkPanel.vue'
import {
  openVault, listVaultTree, readVaultFile, writeVaultFile,
  createVaultFile, onVaultChange, isTauri as checkTauri
} from '@/api/vaultLocal.js'
import { scanVault } from '@/api/vault.js'
import { getTemplate, inferCategoryFromPath } from '@/utils/vault-templates.js'
import { useProjectStore } from '@/store/projectStore.js'

const store = useProjectStore()
const route = useRoute()

const isTauri = ref(checkTauri())
const tree = ref([])
const currentFilePath = ref('')
const currentContent = ref(null)
const originalContent = ref('')
const treeCollapsed = ref(false)
const saveStatus = ref('saved') // saved | saving | dirty
const syncing = ref(false)
const outlineVisible = ref(true)
const contextVisible = ref(false)
const historyVisible = ref(false)
const backlinkVisible = ref(false)
const showSyncMenu = ref(false)
const syncStatusText = ref('')
const currentMetadata = ref({})
const editorView = ref(null)
const vaultPath = ref('')
const editorRef = ref(null)

let unlistenVaultChange = null

const saveStatusLabel = computed(() => {
  const labels = { saved: '已保存', saving: '保存中...', dirty: '未保存' }
  return labels[saveStatus.value] || ''
})

const projectId = computed(() => route.params.projectId || '')

onMounted(async () => {
  if (!projectId.value || !isTauri.value) return

  // Get vault path from project data
  const projectData = store.projectData
  if (projectData?.vault_path) {
    vaultPath.value = projectData.vault_path
    try {
      await openVault(vaultPath.value)
      await refreshTree()
    } catch (err) {
      console.error('[Vault] Failed to open vault:', err)
    }
  }

  // Listen for file changes
  unlistenVaultChange = await onVaultChange((event) => {
    if (event.path === currentFilePath.value && event.event_type === 'modify') {
      // External edit detected — reload if our content is saved
      if (saveStatus.value === 'saved') {
        loadFileContent(currentFilePath.value)
      }
    }
    // Refresh tree on create/remove
    if (event.event_type === 'create' || event.event_type === 'remove') {
      refreshTree()
    }
  })
})

onBeforeUnmount(async () => {
  if (unlistenVaultChange) {
    unlistenVaultChange()
  }
})

async function refreshTree() {
  try {
    tree.value = await listVaultTree()
  } catch (err) {
    console.error('[Vault] Failed to list tree:', err)
  }
}

async function openFile(node) {
  // Save current file first if dirty
  if (saveStatus.value === 'dirty' && currentFilePath.value) {
    await saveFile(currentContent.value)
  }

  currentFilePath.value = node.path
  await loadFileContent(node.path)
}

async function loadFileContent(path) {
  try {
    const result = await readVaultFile(path)
    currentContent.value = result.content
    currentMetadata.value = result.metadata || {}
    originalContent.value = result.content
    saveStatus.value = 'saved'
    editorView.value = editorRef.value?.getEditorView?.() || null
  } catch (err) {
    console.error('[Vault] Failed to read file:', err)
    store.addToast(`讀取文件失敗: ${err}`, 'error')
  }
}

function onContentChange(newContent) {
  currentContent.value = newContent
  saveStatus.value = 'dirty'
}

async function saveFile(content) {
  if (!currentFilePath.value) return
  saveStatus.value = 'saving'
  try {
    await writeVaultFile(currentFilePath.value, content)
    originalContent.value = content
    saveStatus.value = 'saved'
  } catch (err) {
    console.error('[Vault] Failed to save:', err)
    saveStatus.value = 'dirty'
    store.addToast(`保存失敗: ${err}`, 'error')
  }
}

async function handleCreate(parentNode) {
  const category = inferCategoryFromPath(parentNode.path) || parentNode.category
  const name = prompt('輸入文件名（不含 .md）：')
  if (!name) return

  const fileName = name.endsWith('.md') ? name : name + '.md'
  const filePath = parentNode.path ? `${parentNode.path}/${fileName}` : fileName
  const template = getTemplate(category)

  try {
    await createVaultFile(filePath, template)
    await refreshTree()
    // Open the new file
    await openFile({ path: filePath })
    store.addToast(`已創建: ${fileName}`, 'success')
  } catch (err) {
    store.addToast(`創建失敗: ${err}`, 'error')
  }
}

async function syncToGraph() {
  if (!projectId.value) return

  syncing.value = true
  try {
    await scanVault(projectId.value)
    store.addToast('同步完成', 'success')
  } catch (err) {
    store.addToast(`同步失敗: ${err}`, 'error')
  } finally {
    syncing.value = false
  }
}

async function doSync(direction) {
  showSyncMenu.value = false
  if (!projectId.value) return
  syncing.value = true
  syncStatusText.value = '同步中...'
  try {
    const res = await fetch('http://127.0.0.1:5001/api/vault/sync-graph', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id: projectId.value, direction }),
    })
    const data = await res.json()
    if (data.success) {
      const r = data.data
      const parts = []
      if (r.to_vault) parts.push(`→Vault: ${r.to_vault.synced} synced`)
      if (r.to_graph) parts.push(`→Graph: ${r.to_graph.updated} updated`)
      if (r.conflicts?.length) parts.push('保留衝突檔案 ' + r.conflicts.length)
      syncStatusText.value = parts.join(' | ') || '完成'
      store.addToast('圖譜同步完成', 'success')
    } else {
      syncStatusText.value = `失敗: ${data.error}`
    }
  } catch (err) {
    syncStatusText.value = `錯誤: ${err.message}`
  } finally {
    syncing.value = false
    setTimeout(() => { syncStatusText.value = '' }, 5000)
  }
}

async function checkSyncStatus() {
  showSyncMenu.value = false
  if (!projectId.value) return
  try {
    const res = await fetch(`http://127.0.0.1:5001/api/vault/sync-status?project_id=${projectId.value}`)
    const data = await res.json()
    if (data.success) {
      const d = data.data
      syncStatusText.value = `${d.synced_count}/${d.total_nodes} 已同步`
      setTimeout(() => { syncStatusText.value = '' }, 5000)
    }
  } catch (err) {
    console.error('[Vault] Check sync status failed:', err)
  }
}

async function onRollback({ path }) {
  await loadFileContent(path)
  store.addToast(`已回滾: ${path}`, 'success')
}

async function navigateToBacklink(path) {
  if (saveStatus.value === 'dirty' && currentFilePath.value) {
    await saveFile(currentContent.value)
  }
  currentFilePath.value = path
  await loadFileContent(path)
}
</script>
