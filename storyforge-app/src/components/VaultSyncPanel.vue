<template>
  <div class="bg-white/[0.03] border border-border rounded-xl p-4 mt-4">
    <div class="flex items-center gap-2 mb-3">
      <span>📂</span>
      <h3 class="text-sm font-semibold m-0 text-accent">Obsidian Vault</h3>
    </div>

    <div v-if="!vaultLinked">
      <p class="text-xs text-muted-foreground leading-snug mb-3">將項目與本地 Obsidian 倉庫連接，實現 Markdown 工作流同步。</p>
      <div class="flex gap-2">
        <input
          v-model="vaultPath"
          type="text"
          placeholder="輸入 Vault 路徑 (WSL: /mnt/c/Users/..., Windows: C:\Users\...)"
          class="flex-1 bg-black/20 border border-border rounded-md px-2.5 py-1.5 text-xs text-foreground"
        />
        <Button @click="handleLink" :disabled="loading">
          {{ loading ? '連接中...' : '連接' }}
        </Button>
      </div>
    </div>

    <div v-else class="flex flex-col gap-2">
      <div class="flex justify-between text-xs">
        <span class="text-muted-foreground">路徑:</span>
        <span class="font-mono max-w-[150px] overflow-hidden text-ellipsis whitespace-nowrap" :title="vaultPath">{{ vaultPath }}</span>
      </div>
      <div class="flex justify-between text-xs" v-if="status">
        <span class="text-muted-foreground">狀態:</span>
        <span class="font-mono" :class="{
          'text-success': status.sync_status === 'synced',
          'text-warning': status.sync_status === 'pending',
          'text-error': status.sync_status === 'error'
        }">{{ status.sync_status }}</span>
      </div>
      <div class="flex justify-between text-xs" v-if="status">
        <span class="text-muted-foreground">文件數:</span>
        <span class="font-mono">{{ status.file_count || 0 }}</span>
      </div>

      <div class="flex gap-2 mt-2">
        <Button variant="outline" @click="handleScan" :disabled="loading || status?.scanning">
          <span v-if="status?.scanning">掃描中...</span>
          <span v-else>立即掃描</span>
        </Button>
        <Button class="bg-accent/10 text-accent border-accent" @click="handleGenerateOntology" :disabled="loading">
          提取本體
        </Button>
      </div>

      <div v-if="error" class="text-[11px] text-error mt-1">{{ error }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { linkVault, scanVault, getVaultStatus, generateVaultOntology } from '../api/vault'
import { useProjectStore } from '../store/projectStore'
import { Button } from '@/components/ui/button'

const props = defineProps({
  projectId: String
})

const projectStore = useProjectStore()
const vaultPath = ref('')
const vaultLinked = ref(false)
const loading = ref(false)
const status = ref(null)
const error = ref('')

// 取得有效 project ID：優先用 store 中的（可能由 handleLink 生成），否則用 props
const effectiveProjectId = () => projectStore.projectId || props.projectId

const fetchStatus = async () => {
  const pid = effectiveProjectId()
  if (!pid || pid === 'new') return
  try {
    const res = await getVaultStatus(pid)
    if (res.success && res.data?.vault_path) {
      vaultPath.value = res.data.vault_path
      vaultLinked.value = true
      status.value = res.data
    }
  } catch (err) {
    console.error('獲取 Vault 狀態失敗', err)
  }
}

const handleLink = async () => {
  if (!vaultPath.value) return
  loading.value = true
  error.value = ''
  try {
    // 如果 projectId 是 'new'，先生成真實 ID 讓後端能持久化
    let pid = props.projectId
    if (!pid || pid === 'new') {
      pid = 'proj_' + Math.random().toString(36).substring(2, 14)
      projectStore.setProjectId(pid)
    }
    const res = await linkVault({ project_id: pid, vault_path: vaultPath.value })
    if (res.success) {
      vaultLinked.value = true
      await fetchStatus()
    } else {
      error.value = res.error || '連接失敗'
    }
  } catch (err) {
    error.value = 'API 請求出錯'
  } finally {
    loading.value = false
  }
}

const handleScan = async () => {
  loading.value = true
  try {
    const res = await scanVault({ project_id: effectiveProjectId() })
    if (res.success) {
      // 輪詢狀態
      let timer = setInterval(async () => {
        await fetchStatus()
        if (!status.value?.scanning) clearInterval(timer)
      }, 2000)
    }
  } catch (err) {
    error.value = '掃描請求失敗'
  } finally {
    loading.value = false
  }
}

const handleGenerateOntology = async () => {
  loading.value = true
  try {
    const res = await generateVaultOntology({ project_id: effectiveProjectId() })
    if (res.success) {
      alert('本體提取任務已啟動，請在任務面板查看')
    }
  } catch (err) {
    error.value = '本體提取失敗'
  } finally {
    loading.value = false
  }
}

onMounted(fetchStatus)
</script>
